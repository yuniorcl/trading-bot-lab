## Context

Runs write six files per folder (`backtest-metrics-report`): `manifest.json`, `metrics.json`, `trades.csv`, `fills.csv`, `equity.csv` and `summary.md`. Bars live in the Parquet store, read with `load_bars`, and `bar_aggregation` makes 5m from 1m.

ADR-002 says the UI is light, runs no strategy and is separate from the engine. `docs/requirements.md` says: no simulated P&L shown as real; mark feed, date, environment and missing data.

## Goals / Non-Goals

**Goals:**
- A local web UI that reads existing outputs and shows them clearly.
- Testable logic outside Streamlit.

**Non-Goals:**
- Running backtests or replays from the UI.
- Any command to the engine.
- Live data.
- Multi-user access or authentication.
- Persistence beyond the report files.

## Decisions

### D1. Files are the interface
The UI reads only `reports/` and `data/store`, and both are mounted read-only. The UI cannot change a run or start one. This is the simplest form of the UI/engine separation in ADR-002.

### D2. Logic outside Streamlit
- `dashboard/runs.py`: parses the report files into frozen dataclasses. Decimals stay `Decimal`, and times are UTC `datetime`.
- `dashboard/charts.py`: builds `plotly.graph_objects.Figure` from those records and the bars.
- `dashboard/app.py`: only layout and widgets.

Tests cover the first two directly, and the app with Streamlit's own `AppTest`, with no browser.

### D3. Incomplete runs are visible, not hidden
A folder without `manifest.json` or `metrics.json`, or with a file that does not parse, is listed with status `INCOMPLETE` and the reason. It never appears with numbers. A run without `orders.csv` (older reports) opens with fills only, and a note says so.

### D4. What the chart marks
For each order of the symbol-day:
- an entry submitted: a triangle at the submission time and the close of that bar. Bot (STRATEGY origin) and MANUAL are told apart by colour.
- a fill: a dot at the fill's bar close time and its price.
- a stop: a horizontal segment from submission to the end of the order (filled, cancelled or expired) at the stop price.
- a target limit: a horizontal segment, the same way.

The session VWAP is a line. Times are shown in New York time on the axis. Prices are exact strings in the hover text.

### D5. `orders.csv` in the report
The report also writes `orders.csv`, with columns:
- `client_order_id`, `symbol`, `purpose`, `side`, `order_type`;
- `quantity`, `filled_quantity`, `limit_price`, `stop_price`, `stop_loss`;
- `status`, `submitted_at`;
- `origin`, `strategy_id`.

Rows are in submission order. It is byte-stable and never overwritten, like the other files.

Added during implementation: segments need the end of each order, and no file recorded it. The session now records `ended_at` for every terminal order (the fill's bar close, or the virtual time of the cancel or expiry), and `orders.csv` has an `ended_at` column.

### D6. Local only, no telemetry
The `ui` service:
- runs `streamlit run src/trading_bot_lab/dashboard/app.py` with `--server.address 0.0.0.0` inside the container;
- publishes the port only on `127.0.0.1:8501` of the host;
- sets `--browser.gatherUsageStats false`;
- mounts `reports/` and `data/store` read-only, with no `.env`.

It needs a bridge network to publish the port, but it makes no outbound call. Tests keep running in the `test` service with no network.

### D7. Simulation is always labelled
Every page starts with a `SIMULACIÓN` banner. It also shows:
- the run's certification status and its reasons;
- the feed and the dates;
- that P&L is simulated.

## Risks / Trade-offs

- [A run with no orders shows no price chart] → reports do not record which symbol-days the run covered, only what was traded. Showing the universe needs the manifest to carry it: proposed for later.

- [Streamlit and Plotly are large dependencies] → both are already in the project's conventions (ADR-002), and they are installed only in the container.
- [The UI container has a network] → it is needed to publish the port. Mitigations: bound to localhost, no secrets, read-only mounts, telemetry off.

## Migration Plan

- Existing reports open as they are, without orders.
- New reports gain `orders.csv`.

## Open Questions

None blocking. For approval:
- the two dependencies, and the install with network (`make lock` and `make sync`);
- D5: add `orders.csv` to the report;
- D6: the `ui` service on localhost.
