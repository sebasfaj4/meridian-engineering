from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection, RemoteDisconnected
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import json
import unittest
import psycopg
from database import isolated
from engine import new, transition, race, Conflict
from server import serve


class SeatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cluster = isolated(Path(tmp.name)/'db')
        cls.pool = cluster.__enter__()
        cls.addClassCleanup(cluster.__exit__, None, None, None)

    def setUp(self):
        self.show = new(self.pool)
        self.stats = race(self.pool, self.show)
        self.state = transition(self.pool, self.show)
        self.buyer = self.state['buyer']

    def act(self, op):
        return transition(self.pool, self.show, op, self.buyer)

    def test_exclusion(self):
        self.assertEqual((self.stats['holds'], self.stats['errors'], self.state['waiting']), (1, 0, 999))
        self.assertRaises(Conflict, race, self.pool, self.show)

    def test_wrong_buyer(self):
        self.assertRaises(Conflict, transition, self.pool, self.show, 'pay', self.state['queue'][0])
        self.assertEqual(self.act('state')['charges'], 0)

    def test_retries(self):
        with ThreadPoolExecutor(16) as ex:
            results = list(ex.map(self.act, ['pay']*32))
        self.assertEqual(len({r['receipt'] for r in results}), 1)
        self.assertTrue(all(r['charges'] == r['tickets'] == 1 for r in results))
        self.assertRaises(Conflict, self.act, 'expire')

    def test_sql_constraint(self):
        self.act('pay')
        with self.assertRaises(psycopg.errors.UniqueViolation), self.pool.connection() as db:
            db.execute('INSERT INTO tickets SELECT * FROM tickets WHERE show_id=%s', (self.show,))

    def test_timeout_on_payment(self):
        with self.pool.connection() as db:
            db.execute("UPDATE shows SET deadline=now()-interval '1 second' WHERE id=%s", (self.show,))
        self.assertRaises(Conflict, self.act, 'pay')
        self.assertEqual(self.act('state')['buyer'], self.state['queue'][0])
        self.assertEqual(self.act('state')['charges'], 0)

    def test_advance(self):
        result = self.act('expire')
        self.assertEqual(result['buyer'], self.state['queue'][0])
        self.assertRaises(Conflict, self.act, 'expire')
        self.assertRaises(Conflict, self.act, 'pay')
        self.assertEqual(transition(self.pool, self.show, 'pay', result['buyer'])['tickets'], 1)

    def test_pay_vs_expire(self):
        def run(op):
            try:
                return self.act(op)
            except Conflict:
                return None
        with ThreadPoolExecutor(2) as ex:
            self.assertEqual(sum(bool(v) for v in ex.map(run, ['pay', 'expire'])), 1)
        s = self.act('state')
        self.assertEqual(s['tickets'], int(s['buyer'] == self.buyer))

    def test_socket_loss(self):
        with serve(self.pool, 0) as api:
            thread = Thread(target=api.serve_forever, daemon=True)
            thread.start()
            try:
                def post(op):
                    conn = HTTPConnection(*api.server_address, timeout=5)
                    try:
                        body = dict(op=op, buyer=self.buyer, show=self.show)
                        conn.request('POST', '/api', json.dumps(body), {'Content-Type':'application/json'})
                        return json.load(conn.getresponse())
                    finally:
                        conn.close()
                with self.assertRaises(RemoteDisconnected):
                    post('drop')
                self.assertEqual(post('state')['charges'], 1)
                self.assertEqual(post('pay')['receipt'], post('pay')['receipt'])
            finally:
                api.shutdown()
                thread.join()

    def test_reset_isolation(self):
        self.act('pay')
        self.assertEqual(transition(self.pool, new(self.pool))['tickets'], 0)
        self.assertEqual(self.act('state')['tickets'], 1)


class Restart(unittest.TestCase):
    def test_cluster_restart(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'db'
            with isolated(path) as pool:
                show = new(pool)
                race(pool, show)
                buyer = transition(pool, show)['buyer']
                first = transition(pool, show, 'pay', buyer)
            with isolated(path) as pool:
                after = transition(pool, show, 'pay', buyer)
                self.assertEqual(first['receipt'], after['receipt'])
                self.assertEqual(after['tickets'], 1)


class FailureTests(unittest.TestCase):
    def test_rollback_between_charge_and_ticket(self):
        with TemporaryDirectory() as tmp, isolated(Path(tmp)/'db') as pool:
            show = new(pool)
            race(pool, show)
            buyer = transition(pool, show)['buyer']
            with pool.connection() as db:
                db.execute("""CREATE FUNCTION fail_ticket() RETURNS trigger LANGUAGE plpgsql
                              AS $$ BEGIN RAISE EXCEPTION 'test fault'; END; $$""")
                db.execute("""CREATE TRIGGER inject BEFORE INSERT ON tickets
                              FOR EACH ROW EXECUTE FUNCTION fail_ticket()""")
            with self.assertRaises(psycopg.errors.RaiseException):
                transition(pool, show, 'pay', buyer)
            s = transition(pool, show)
            self.assertEqual((s['tickets'], s['charges'], s['receipt']), (0, 0, None))
            with pool.connection() as db:
                db.execute('DROP TRIGGER inject ON tickets')
            self.assertEqual(transition(pool, show, 'pay', buyer)['charges'], 1)

    def test_other_buyer_cannot_replay_payment(self):
        with TemporaryDirectory() as tmp, isolated(Path(tmp)/'db') as pool:
            show = new(pool)
            race(pool, show)
            state = transition(pool, show)
            first = transition(pool, show, 'drop', state['buyer'])
            self.assertRaises(Conflict, transition, pool, show, 'pay', state['queue'][0])
            receipt = transition(pool, show, 'pay', state['buyer'])
            self.assertEqual(receipt['receipt'], first['receipt'])
            self.assertEqual((receipt['charges'], receipt['tickets']), (1, 1))
