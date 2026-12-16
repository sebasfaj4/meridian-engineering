# LastSeat

**1,000 buyers want the last seat at Echo Hall.**

The part I wanted to test comes just after checkout. The box office has issued E12, but the connection drops before the buyer sees a receipt. What should happen if they press the button again?

Echo Hall is fictional. Every $85 charge is a test record. The app never contacts a payment provider.

[Download the offline demo](https://github.com/sebasfaj4/meridian-engineering/raw/refs/heads/main/LastSeat/demo.html?download=1) · [30-second video (MP4)](https://raw.githubusercontent.com/sebasfaj4/meridian-engineering/main/LastSeat/LastSeat.mp4) · [Test runs](https://github.com/sebasfaj4/meridian-engineering/actions/workflows/lastseat.yml)

![Echo Hall after three retries, with one charge and one ticket](LastSeat.png)

## Try it in 30 seconds

If your browser shows code, open [demo.html](demo.html) on GitHub and select **Download raw file**. Double-click the saved HTML file to play offline.

1. **Open the queue** and find the buyer holding E12. The next five buyers appear below the map.
2. Choose **Lose the confirmation**. This completes the simulated purchase and cuts the reply. The buyer sees no receipt. Look just below the ticket to check what the box office recorded.
3. Choose **Retry checkout**, then **Retry purchase** twice. The receipt number stays the same. **What happened** keeps the lost confirmation visible and groups the retries. **Full history** shows them individually, in order.
4. Choose **Start over**, open the queue and select **Let hold expire**. Check that the next buyer gets two minutes and the charge count stays at zero.

For the counterexample, open **How could E12 sell twice?** Both buyers see an available seat. Each completes checkout using that old answer. This four-step example runs separately in JavaScript and never writes to the real test database.

Use Tab to reach a row or E12, Enter or Space to inspect it, and Escape to close the dialog. The timer keeps running while the dialog is open.

## Which version am I looking at?

- **Offline demo** uses a fixed queue of 1,000 distinct buyer IDs in memory. It simulates a lost reply without making a network request. Reloading clears the run.
- **Local server** serves the same page. It sends requests to Python, starts a real race for the PostgreSQL row and can close an HTTP connection after commit. Open **How this run works** for the current race measurements. The booking history survives a refresh in the same tab. The performance sample lasts only until the page reloads.

## Run the server

Use Python 3.11 on macOS or Linux as an ordinary user. Run these commands in the extracted LastSeat folder. The first installation needs internet access for Python packages, including PostgreSQL binaries from pgserver. No existing database, container or account is required.

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python load.py
python server.py
```

Open [127.0.0.1:8043](http://127.0.0.1:8043/). Use Ctrl+C to stop both processes. The server starts a dedicated cluster under .cluster with a private Unix socket and no PostgreSQL TCP listener. Tests and the load generator each create separate temporary clusters. If PGHOSTADDR or PGSERVICE is set, use a clean terminal environment. Only one server should own the local cluster.

The browser keeps a run ID for the tab. Reloading the tab reads the saved run. Start over opens a new one and leaves the previous audit history in the database. A new tab can start a separate simulation. The API is for loopback use with synthetic data only.

## What I measured

A run of `python load.py` from a fresh extraction on an Apple M5 Pro, macOS 27.2.1 arm64, Python 3.11.18, PostgreSQL 16.2 and psycopg 3.3.10.

| Measurement | Result |
| --- | ---: |
| Admission attempts | 1,000 |
| Peak attempts in flight | 16 |
| Hold winners / waiting buyers | 1 / 999 |
| Admission errors | 0 |
| Admission wall time | 0.117 s |
| Admission latency p95 | 2.81 ms |
| Payment calls for the winning buyer | 32 |
| Distinct receipts / charges / tickets | 1 / 1 / 1 |

One HTTP command starts the race. The load generator calls the same engine directly. It shuffles buyer IDs with seed 731 and submits 1,000 tasks to 16 threads with a 16-connection pool. The measured peak counts active workers, including workers waiting on locks. The critical section for E12 is serial. Thread scheduling can change the winner.

I time each successful attempt from worker start through connection checkout, lock wait and commit. The nearest-rank p95 excludes executor queue time, HTTP, rendering and database startup. Wall time includes executor scheduling. The separate payment burst uses 32 calls on up to 16 workers. The live UI measures each run independently. Timing varies with machine load. These figures describe a single local test.

## Why the retry is safe

- **Admission.** Each run owns one row in shows. A worker locks that row with SELECT FOR UPDATE, inserts the buyer and assigns the first hold. The unique request key rejects repeat admissions. Queue order follows the sequence allocated inside the lock, which can differ from arrival at the network.
- **Expiry.** The database checks its clock after locking. A read or checkout can expire an overdue hold. The next unexpired request gets 120 seconds. The shortcut expires the current buyer only. A late payment commits the reassignment before returning a conflict.
- **Payment.** One run represents one seat at one performance. The run and current buyer identify the purchase. A matching retry reads the original receipt. The primary keys permit only one charge and one ticket per run. A composite foreign key ties the ticket to the charged buyer. Both inserts and their audit entries commit together.
- **Lost response.** The HTTP handler finishes that transaction, then closes the socket without an HTTP body or status. The UI reads the ledger separately while keeping the buyer's receipt hidden until retry. The socket test checks the disconnect directly. The restart test stops PostgreSQL, starts it again and verifies the original receipt.
- **Audit.** Each admission has a requests row. The audit table records state changes, rejected payments and replays in sequence order. The UI shows UTC times and the next five buyers. The audit log is inspectable but has no tamper protection.

## API

POST JSON to `/api` with Content-Type application/json. Start with this request.

```sh
curl -H 'Content-Type: application/json' -d '{"op":"new"}' http://127.0.0.1:8043/api
```

Reuse the returned show UUID for all subsequent operations. Use the numeric buyer from the race response for checkout.

| op | Additional fields | Effect |
| --- | --- | --- |
| new | none | Open an independent run |
| race | show | Start admissions once and return stats |
| state | show | Read the ledger, applying due expiry |
| expire | show, buyer | Advance an unpaid hold |
| pay | show, buyer | Purchase or replay |
| drop | show, buyer | Commit then cut the response |

Invalid inputs return 400. Stale buyers, duplicate race starts and incompatible transitions return 409. The application checks buyer IDs but has no identity verification.

## Boundaries

This design deliberately serializes one hot seat. It does not model multi-seat orders or a distributed queue. Expiry is lazy, with the live page checking at the deadline. A process failure during admissions can strand a running batch. Start a new run in that case. A real provider would need its own idempotency key and a reconciliation path for uncertain outcomes. The local charge is just a row in the same transaction.

## Two failures worth comparing

I test both sides of the commit. In one test, a temporary trigger rejects the ticket insert after the charge insert. PostgreSQL rolls back both, and a fresh attempt can succeed. In another, the connection closes after commit. Both records survive, and the next request returns the original receipt. The same missing confirmation can require two different database outcomes.

The 12 tests also cover buyer mismatches before and after a sale, concurrent purchases, duplicate ticket prevention, competing expiry and payment, queue order, reset isolation and restarting PostgreSQL. The included CI workflow runs the tests and the load generator without imposing a timing threshold.

The buyer ID in this demo is a selector, not a credential. Anyone with a run ID can read that run. The rejected-buyer test checks purchase rules only. Keep this simulator on loopback.
