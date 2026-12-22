## Why

Phase 4 promises a first screen (T3.5, T4.2, part of T0.4). Today the results of `make backtest` and `make replay` are CSV and JSON files. The user wants to **see** the application: runs, their assumptions, the chart of the day with what the bot did, and a comparison between runs. It is read-only: the UI decides nothing and sends no orders (ADR-002).

## What Changes

- **New dependencies**, only in the container, after the user's explicit approval of the install, which needs network:
  - `streamlit` for the web UI;
  - `plotly` for the charts.

  Both are already named in the project's conventions.
- **Read model** (`dashboard/runs.py`, pure Python, no Streamlit). It lists the runs found in `reports/backtests/` and `reports/replays/` and reads their files into typed records:
  - manifest and metrics;
  - trades, fills, orders and equity.

  A folder missing files, or with unreadable ones, is listed as **incomplete** with the reason. It is not shown as a valid run.
- **Charts** (`dashboard/charts.py`, Plotly, testable without a browser):
  - **candlesticks** of a symbol-day from the store, in 1m or 5m (with the existing aggregation), with the session VWAP;
  - **markers** for entries submitted (bot or manual), fills, stops and targets;
  - **equity curve** of a run.
- **App** (`dashboard/app.py`, Streamlit, thin), with three pages:
  - **Runs:** table of runs, with metrics, certification status and reasons.
  - **Run:** manifest, metrics, trades, the chart of each symbol-day it traded, and the equity curve.
  - **Compare:** two or more runs side by side, with their manifests' differences.

  A permanent **SIMULACIÓN** banner, plus feed and dates. P&L is always labelled simulated.
- **`orders.csv` in the report** (backtest-metrics-report, MODIFIED), so the chart can show orders that never filled (stops, targets). It holds:
  - client id, symbol, purpose, side, type, quantity, filled, prices, status;
  - submission time, origin and strategy.

  Older reports without it still open, with fills only.
- **`make ui`** runs Streamlit in a new `ui` container service:
  - published **only on 127.0.0.1:8501**;
  - usage statistics off;
  - read-only mounts of `reports/` and `data/store`.

## Capabilities

### New Capabilities
- `dashboard-readonly`: run listing, run detail, charts with annotations, comparison and the simulation banner.

### Modified Capabilities
- `backtest-metrics-report`: the report also writes `orders.csv`.
- `backtest-runner`: the result records when each order ended, so stops and targets can be drawn over their life. This was added during implementation.

## Impact

- **New:**
  - `dashboard/` package and its tests;
  - `ui` service in `compose.yaml`;
  - `make ui`.
- **Modified:**
  - `backtest/report.py` (`orders.csv`);
  - `pyproject.toml` and `uv.lock` (2 dependencies).
- **Network:** only for `make lock` and `make sync` when installing, with approval. The UI serves on localhost and calls no external service.
- **Out of scope:**
  - controls that act on the engine (phase 5 and later);
  - live data;
  - TradingView;
  - authentication: local use only.
