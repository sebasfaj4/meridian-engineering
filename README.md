# Meridian Engineering · Systems & Data

I use two small simulations to investigate what went wrong when a system looks almost right. Both are independent personal projects. All services, transactions and incident records are simulated.

- **[SignalDesk](SignalDesk/README.md)** — DNS is back, but the portal is still offline. Follow the dependency map, restore the database and check which tickets missed their deadlines. [Standalone HTML](SignalDesk/demo.html)
- **[StreamAudit](StreamAudit/README.md)** — Sales are $50 short. Add a late event, compare arrival order with event time and rebuild the totals from the log. [Standalone HTML](StreamAudit/demo.html)

Download the repository and open either demo.html locally for a guided replay. GitHub shows the HTML source. To change the order of events or import your own sample records, run the local Python app.

## Run and test

Use Python 3.11 or later with SQLite. No external packages or credentials are needed. From the repository root, choose one folder.

```sh
cd SignalDesk  # or cd StreamAudit
python3 -m unittest -v
python3 smoke.py
python3 server.py
```

Open [SignalDesk](http://127.0.0.1:8041/) or [StreamAudit](http://127.0.0.1:8042/). Stop the server with Ctrl+C before running the smoke test again. It uses a temporary database and compares responses across a restart.

Run `python3 build.py` in the app folder after changes. CI tests both apps and checks that each committed replay matches its source.
