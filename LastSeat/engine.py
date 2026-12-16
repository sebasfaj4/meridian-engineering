from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from time import perf_counter
from random import Random
from uuid import uuid4
from math import ceil


class Conflict(Exception):
    pass


def event(db, show, action, buyer=None):
    db.execute('INSERT INTO audit(show_id,event,buyer) VALUES(%s,%s,%s)', (show, action, buyer))


def new(pool):
    show = str(uuid4())
    with pool.connection() as db:
        db.execute('INSERT INTO shows(id) VALUES(%s)', (show,))
        event(db, show, 'Inventory opened')
    return show


def lock(db, show):
    row = db.execute('SELECT phase,holder FROM shows WHERE id=%s FOR UPDATE', (show,)).fetchone()
    if not row:
        raise Conflict('Unknown run')
    return row


def assign(db, show, buyer):
    db.execute("""UPDATE shows SET holder=%s,deadline=clock_timestamp()+interval '120 seconds'
                  WHERE id=%s""", (buyer, show))
    event(db, show, 'Hold granted', buyer)


def attempt(pool, show, buyer):
    with pool.connection() as db:
        phase, holder = lock(db, show)
        if phase != 'running':
            raise Conflict('Admission closed')
        db.execute('INSERT INTO requests(show_id,buyer) VALUES(%s,%s)', (show, buyer))
        if holder is None:
            assign(db, show, buyer)
        return holder is None


def race(pool, show, workers=16):
    with pool.connection() as db:
        if lock(db, show)[0] != 'ready':
            raise Conflict('Run already started')
        db.execute("UPDATE shows SET phase='running' WHERE id=%s", (show,))
        event(db, show, 'Race started')
    buyers = list(range(1, 1001))
    Random(731).shuffle(buyers)
    gate = Lock()
    active = peak = 0

    def timed(buyer):
        nonlocal active, peak
        with gate:
            active += 1
            peak = max(peak, active)
        start = perf_counter()
        try:
            won = attempt(pool, show, buyer)
            return (perf_counter()-start)*1000, won, None
        except Exception as exc:
            return None, False, type(exc).__name__
        finally:
            with gate:
                active -= 1

    start = perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as executor:
        results = list(executor.map(timed, buyers))
    elapsed = perf_counter()-start
    ms = sorted(t for t, _, err in results if not err)
    errors = [err for _, _, err in results if err]
    with pool.connection() as db:
        lock(db, show)
        db.execute("UPDATE shows SET phase='open' WHERE id=%s", (show,))
        event(db, show, f'{len(ms)} admissions recorded')
    return dict(attempts=len(results), holds=sum(w for _, w, _ in results),
                peak=peak, errors=len(errors), types=sorted(set(errors)),
                seconds=round(elapsed, 3), p95=round(ms[ceil(.95*len(ms))-1], 2) if ms else None)


def transition(pool, show, action='state', buyer=None):
    # Defer rejection until after commit so a late request can't undo an expiry.
    error = None
    with pool.connection() as db:
        phase, holder = lock(db, show)
        receipt = db.execute('SELECT receipt FROM charges WHERE show_id=%s', (show,)).fetchone()
        if action != 'state' and phase != 'open':
            raise Conflict('Wait for the race to finish')
        if phase == 'open' and holder and not receipt:
            due = db.execute('SELECT deadline<=clock_timestamp() FROM shows WHERE id=%s',
                             (show,)).fetchone()[0]
            if due or (action == 'expire' and buyer == holder):
                db.execute('UPDATE requests SET expired=true WHERE show_id=%s AND buyer=%s',
                           (show, holder))
                event(db, show, 'Hold expired', holder)
                next_row = db.execute("""SELECT buyer FROM requests WHERE show_id=%s
                                         AND NOT expired ORDER BY seq LIMIT 1""", (show,)).fetchone()
                if next_row:
                    assign(db, show, next_row[0])
                else:
                    db.execute('UPDATE shows SET holder=NULL,deadline=NULL WHERE id=%s', (show,))
                if action in ('pay', 'drop'):
                    error = 'Hold expired'
            elif action == 'expire':
                error = 'Stale hold'
        elif action == 'expire':
            error = 'No unpaid hold'
        if action in ('pay', 'drop') and not error:
            if not holder or buyer != holder:
                error = 'Only the current holder can pay'
            elif receipt:
                event(db, show, 'Receipt replayed', buyer)
            else:
                db.execute('INSERT INTO charges VALUES(%s,%s,%s,8500)', (show, buyer, uuid4()))
                db.execute('INSERT INTO tickets VALUES(%s,%s)', (show, buyer))
                event(db, show, 'Charge recorded', buyer)
                event(db, show, 'Ticket issued', buyer)
            if action == 'drop' and not error:
                event(db, show, 'Response cut requested', buyer)
        if error:
            event(db, show, 'Rejected · '+error, buyer)
        data = snapshot(db, show)
    if error:
        raise Conflict(error)
    return data


def snapshot(db, show):
    phase, buyer, left = db.execute("""SELECT phase,holder,
        greatest(0,ceil(extract(epoch FROM deadline-clock_timestamp())))::int
        FROM shows WHERE id=%s""", (show,)).fetchone()
    count, waiting = db.execute("""SELECT count(*),count(*) FILTER (WHERE NOT expired)
                                  FROM requests WHERE show_id=%s""", (show,)).fetchone()
    queue = db.execute("""SELECT buyer FROM requests WHERE show_id=%s AND NOT expired
                          ORDER BY seq LIMIT 5 OFFSET 1""", (show,)).fetchall()
    charge = db.execute('SELECT receipt FROM charges WHERE show_id=%s', (show,)).fetchone()
    tickets = db.execute('SELECT count(*) FROM tickets WHERE show_id=%s', (show,)).fetchone()[0]
    audit = db.execute("""SELECT event,buyer,to_char(moment AT TIME ZONE 'UTC','HH24:MI:SS.MS')
                          FROM audit WHERE show_id=%s ORDER BY seq""", (show,)).fetchall()
    return dict(show=show, phase=phase, buyer=buyer, left=left, count=count,
                waiting=0 if tickets else max(0, waiting-1),
                queue=[] if tickets else [r[0] for r in queue], tickets=tickets,
                receipt=str(charge[0]) if charge else None, charges=int(bool(charge)), audit=audit)
