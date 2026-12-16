# Meridian Engineering · Systems & Data

Three independent projects built around simulated incidents, transactions and services.

## [LastSeat](LastSeat/README.md)

1,000 buyers want the last seat at Echo Hall. The box office issues the ticket, but the connection drops before the buyer sees a receipt. Try checkout again and see what happens to the charge.

[Download the offline demo](https://github.com/sebasfaj4/meridian-engineering/raw/refs/heads/main/LastSeat/demo.html?download=1) · [30-second video (MP4)](https://raw.githubusercontent.com/sebasfaj4/meridian-engineering/main/LastSeat/LastSeat.mp4) · [Test runs](https://github.com/sebasfaj4/meridian-engineering/actions/workflows/lastseat.yml)

If your browser shows code, open [demo.html](LastSeat/demo.html) on GitHub and select **Download raw file**. Double-click the saved HTML file to play offline. For the database race, see [setup and measured results](LastSeat/README.md). The local Python app starts its own PostgreSQL cluster.

[![LastSeat showing the booking history for E12](LastSeat/LastSeat.png)](LastSeat/README.md)

## SignalDesk and StreamAudit

- **[SignalDesk](SignalDesk/README.md)** — DNS is back, but the portal is still offline. Follow the dependency map, restore the database and check which tickets missed their deadlines. [Standalone HTML](SignalDesk/demo.html)
- **[StreamAudit](StreamAudit/README.md)** — Sales are $50 short. Add a late event, compare arrival order with event time and rebuild the totals from the log. [Standalone HTML](StreamAudit/demo.html)

Use Python 3.11 or later with SQLite. No external packages or credentials are needed. From the repository root, choose one folder.

```sh
cd SignalDesk  # or cd StreamAudit
python3 -m unittest -v
python3 smoke.py
python3 server.py
```

Open [SignalDesk](http://127.0.0.1:8041/) or [StreamAudit](http://127.0.0.1:8042/). Stop the server with Ctrl+C before running the smoke test again. It uses a temporary database and compares responses across a restart.

Run `python3 build.py` in the app folder after changes. CI tests both apps and checks that each committed replay matches its source.
