## Why

The runner (`backtest-runner`) leaves a full trace: orders, fills, risk assessments and an equity point per bar. A trace is not an answer. To judge a strategy we need the metrics of `docs/validation.md`, computed always the same way, plus a manifest that says exactly what was run so any result can be reproduced and audited (phase 3, T3.4).

## What Changes

- **Trades from fills** (`backtest/trades.py`). A trade runs from the first fill that opens a position in a symbol until the position is flat again. Each trade records:
  - symbol and direction;
  - entry and exit times;
  - quantity, average entry and average exit;
  - gross P&L, fees and net P&L;
  - initial risk in USD and the result in R;
  - MAE and MFE per share, from the bars inside the trade.

  A position still open at the end is reported as an **open trade**, apart from the closed ones.
- **Metrics** (`backtest/metrics.py`), only on closed trades:
  - gross and net P&L, fees;
  - trades, winners, losers and break-even, win rate;
  - profit factor, expectancy in USD and in R;
  - average winner and average loser;
  - max drawdown in USD and %, from the equity curve;
  - entries proposed, rejected and filled, and the fill ratio;
  - turnover;
  - a breakdown by direction, by symbol and by session day.

  A ratio without a denominator (for example profit factor with no losers) is reported as undefined, not as 0 or infinity.
- **Run manifest** (`backtest/manifest.py`):
  - run id, strategy id and version;
  - dataset fingerprint (from `load_bars`), config hash, code commit, seed;
  - fill and cost model, calendar;
  - whether the run is exploratory or certified, with its reasons (assumed locates, hypothesis costs).

  The caller passes the commit and the fingerprint; the library does no git or file reads for them.
- **Report files** (`backtest/report.py`): `write_report(out_dir)` writes `manifest.json`, `metrics.json`, `trades.csv`, `fills.csv`, `equity.csv` and `summary.md`. The files are byte-stable (same inputs, same bytes), never overwrite, and money is written as exact decimals.

## Capabilities

### New Capabilities
- `backtest-metrics-report`: trades, metrics, manifest and report files of a backtest run.

### Modified Capabilities
- `backtest-runner`: the result also counts the entries the strategy proposed, so rejected entries can be counted (risk rejections never become orders).

## Impact

- New: `backtest/trades.py`, `backtest/metrics.py`, `backtest/manifest.py`, `backtest/report.py` and their tests.
- No new dependency and no network. No CLI yet: the first run with real data, and its CLI, come with `first-strategy-hypothesis`.
