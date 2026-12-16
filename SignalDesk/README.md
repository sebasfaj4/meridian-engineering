# SignalDesk

Personal portfolio · **Meridian Engineering · Systems & Data**

I made this demo for Ascent AI Labs to see why a portal might stay down after DNS comes back. This is an independent project with simulated data.

Open **demo.html** at minute 20. DNS is healthy again, but the portal is still down. The API needs both Identity and Database. Select **Restore database** and watch the portal recover. Both tickets still show a missed deadline.

I wanted to know how many tickets I actually need when several checks fail together. I use a local check to open a ticket and the dependency map to explain which other services are blocked. That choice depends on good probes. If a local check fails whenever its upstream service does, the queue will overstate the number of faults.

The HTML replay starts at step four. Pick any step to see the state after all actions up to that point. Run the Python app to choose your own order.

## Run locally

From this extracted folder, use Python 3.11+ with SQLite window functions. No packages or keys required.

    python3 -m unittest -v
    python3 smoke.py
    python3 server.py

Open http://127.0.0.1:8041/ and click Reset before a fresh walkthrough. Stop with Ctrl+C. Run smoke.py with the port free. It tests a temporary copy through HTTP, restarts the process and compares the resulting JSON. Run python3 build.py to regenerate demo.html after edits.

## Architecture and operations

Vanilla JS in index.html sends JSON to server.py. Each POST runs app.py inside a SQLite transaction with a write lock. State persists in demo.sqlite next to the code. Reset erases this demo's records. Use one browser at a time. This local portfolio exercise has synthetic inputs, no authentication and no production deployment. Keep it on loopback and avoid sensitive data.

    curl -H 'Content-Type: application/json' -d '{"action":"Read"}' http://127.0.0.1:8041/api

Try `Fail DNS`, `Fail Database`, `Advance 20`, `Recover DNS` and `Recover Database` in that order. The access controls send `Fail Identity` and `Recover Identity`. Use `Fail` or `Recover` followed by any exact node name. `Read` returns the current state and the last 30 actions. `Reset` clears the simulation. Unknown actions return 400.

## Two checks I use

- Select **DNS down**. Five services lose health, but only one ticket opens. In the local app, take Gateway offline as well. Mia already has DNS, so Sam gets Gateway. Repeat the action and check that the partial unique index prevents a second open ticket for Gateway.
- Select **Lock access** in the replay. The Identity incident needs a technician with the Security skill. **Restore access** closes it within the deadline. This models a lockout without handling real credentials.

## Decision rules

Independent simulated local probes identify direct faults. A topologically ordered dependency graph propagates the union of root causes. A failed upstream dependency alone never creates another ticket. This assumes perfect local probes and an acyclic static graph. Priority uses potential impact including the root, even when outages overlap. Three or more nodes get P1 (15 minutes), two P2 (30), one P3 (60). Assignment minimizes open tickets among qualified technicians with alphabetical ties. The clock moves only when you select **Wait 20 min**. Resolution after the deadline counts as a breach.
