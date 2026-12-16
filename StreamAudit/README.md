# StreamAudit

Personal portfolio · **Meridian Engineering · Systems & Data**

I made this example for Ascent AI Labs to see how a late sale could explain a $50 gap. This is an independent project with simulated data.

Open **demo.html**. The sales file has S1 and S3, and the control says $650. I can account for only $600. Select **Add late sale**, then filter the event table to Sales. S2 belongs at minute 4 even though it arrived last.

I keep two records of the batch. The delivery log shows what came in, including mistakes. The event table holds the first valid version of each source and ID. I can replay the log without counting a sale twice. The tradeoff is that a legitimate correction with the same ID needs review.

The HTML replay starts at step four. Pick any step to see the state after all actions up to that point. Run the Python app to choose your own order.

## Run locally

From this extracted folder, use Python 3.11+ with SQLite window functions. No packages or keys required.

    python3 -m unittest -v
    python3 smoke.py
    python3 server.py

Open http://127.0.0.1:8042/ and click Reset before a fresh walkthrough. Stop with Ctrl+C. Run smoke.py with the port free. It tests a temporary copy through HTTP, restarts the process and compares the resulting JSON. Run python3 build.py to regenerate demo.html after edits.

## Architecture and operations

Vanilla JS in index.html sends JSON to server.py. Each POST runs app.py inside a SQLite transaction with a write lock. State persists in demo.sqlite next to the code. Reset erases this demo's records. Use one browser at a time. This local portfolio exercise has synthetic inputs, no authentication and no production deployment. Keep it on loopback and avoid sensitive data.

    curl -H 'Content-Type: application/json' -d '{"action":"Read"}' http://127.0.0.1:8042/api

The controls send `Sales`, `Support`, `Telemetry`, `Dirty batch` (**Test bad rows**), `Late arrival` (**Add late sale**) and `Replay all` (**Rebuild totals**). `Read` includes the last 50 deliveries. `Reset` clears both tables. Unknown actions return 400.

## Checks worth repeating

Start from Reset and load the three sources once each. **Test bad rows** adds a duplicate, a changed amount using an existing key, a negative duration and a record with missing fields. Check the log to see why none changed the totals.

After **Add late sale**, the running sales totals in cents are 10,000, 15,000 and 65,000. **Rebuild totals** should leave 11 deliveries, seven unique events, one duplicate and three quarantined rows. Each source has one high flag. The replay test compares the full response.

In the local app, submit the sample JSON twice. Only the first delivery should change the gap. Reset before repeating the baseline case.

## API and SQL

    curl -H 'Content-Type: application/json' -d '{"action":"Import","records":[{"source":"Support","id":"T9","minute":15,"value":30}]}' http://127.0.0.1:8042/api
    curl -H 'Content-Type: application/json' -d '{"action":"Filter Support"}' http://127.0.0.1:8042/api

Filter Sales, Filter Support and Filter Telemetry narrow the timeline while retaining global metrics. Requests are limited to 64 KiB. Each row requires exactly four keys. IDs use 1–20 ASCII letters or digits. Minute is an integer from 0 to 1439. Value is an integer from 0 to 10,000,000 in cents, minutes or milliseconds respectively.

First valid (source, id) wins. Invalid and conflicting deliveries remain in the log but never enter the projection. The timeline SQL view sorts within source by minute then ID for cumulative sums. The metrics view groups counts, sums, averages and inclusive threshold flags (50,000 cents, 60 minutes, 500 ms). These are deterministic rules without statistical training. Replay assumes unchanged validation rules. Full rebuilds and unpaginated event responses suit small single-day datasets only.
