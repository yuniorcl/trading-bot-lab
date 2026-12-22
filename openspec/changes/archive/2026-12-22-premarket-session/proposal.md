## Why

ADR-014 (accepted 2026-12-22): the tutor makes most of his short P&L between 07:00 and 09:30 ET, a window the engine cannot simulate today, because `BacktestSession.process` drops every non-regular bar. The user's TradingView strategy v7 claims the opposite ("mechanical shorts lose in premarket"). Only a backtest can settle it, and the next strategy, `top-short-strategy`, needs premarket to be tested at all. The stored SIP 1m bars already include premarket, so no download is needed.

## What Changes

- **Opt-in per strategy.** The strategy config gets `premarket: false|true` (default `false`). Without it, a run is identical to today: Lower High SHORT 0.1.0 and its reports do not change.
- **Premarket bars, 04:00–09:30 ET, enter the session loop** when the strategy opts in. After-hours stays out (the user's rule R9).
- **Conservative premarket execution** (ADR-014 §3, assumptions to be tuned later):
  - MARKET becomes a marketable LIMIT at the decision bar's close ± an offset. An entry limit lives one bar.
  - No native stop: a *mental stop* triggers when a bar reaches the stop and sends a marketable LIMIT close from the next bar, re-priced each bar until it fills. At 09:30 the native STOP takes over.
  - Its own spread, slippage and volume participation, from a new `premarket` block in `config/backtest.yaml`.
- **Trace.** The manifest adds the not-certified reason `premarket execution is a hypothesis`, and `metrics.json` adds `by_session` (PREMARKET / REGULAR, by entry time).
- **Laboratorio.** A "Premarket" checkbox; with it, the entry window can start from 04:00.

## Capabilities

### Modified Capabilities
- `backtest-runner`: premarket bars are processed when enabled, with conservative execution.
- `lower-high-short`: the config carries `premarket`, and the entry window must lie inside the enabled sessions.
- `backtest-metrics-report`: results split by session; premarket runs are marked as not certified.
- `project-config`: the validated `premarket` execution block.
- `strategy-lab`: premarket can be switched on per run.

## Impact

- Code: `config/models.py`, `backtest/session.py` (plus a small premarket execution module), `backtest/fill_model.py` (costs per bar), `backtest/cli.py`, `backtest/metrics.py`, `backtest/manifest.py`, `strategies/config.py`, `dashboard/app.py` and `dashboard/lab.py`.
- Config: `config/backtest.yaml` (new `premarket` block) and `config/strategies/lower-high-short.yaml` (`premarket: false`).
- No network, no new dependency, no broker. Research only (ADR-013).
- Known limit, unchanged: the tutor watchlist makes a symbol eligible from the tutor's first trade, so the bot cannot enter before him.
