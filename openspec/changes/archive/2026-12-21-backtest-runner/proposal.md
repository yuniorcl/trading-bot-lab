## Why

Every piece exists: bars, strategy signals, risk, orders, ledger, exit manager, costs and fills. What is missing is the **loop** that replays history through them in time order, the same way the live engine would, without seeing the future and without inventing fills. That loop is the backtest runner (phase 3, T3.2). Metrics and the first strategy come after it.

## What Changes

- **`Strategy` port** (`backtest/strategy.py`), the first consumer of a port:
  - `strategy_id`, `version`;
  - `on_bar(bar, history) -> Sequence[EntryProposal]`, where `history` holds only that symbol's bars known so far.
  - An `EntryProposal` is: side, order type, limit price, requested quantity, stop, exit targets, breakeven, `exit_by` and evidence.
  - The runner turns each proposal into a `Signal` and an `OrderIntent` and owns the ids and the times, so a strategy cannot date a decision.
- **`run_backtest(...) -> BacktestResult`** (`backtest/runner.py`). Its inputs are:
  - the closed bars;
  - a strategy;
  - risk limits and costs;
  - participation;
  - initial equity;
  - short availability;
  - a run id.

  It processes bars in `(available_at, symbol)` order, **regular session only**. For each bar:
  1. advance the virtual clock to the bar's `available_at`; when the US session day changes, expire DAY orders and start a new ledger session;
  2. **fills:** evaluate that symbol's working orders on the bar (`fill-model`) and record the fills in the ledger. When an entry fills, its protective stop is **attached**: active from that same bar and evaluated right after the entry (stop-first conservatism);
  3. **marks:** the ledger marks positions at the bar's adverse extreme (low for a long, high for a short); the daily-loss latch is checked;
  4. **exits:** for each position with a plan, step the hybrid rule (mark = close) and reconcile its desired orders with the working ones: cancel what changed, submit what is missing, as `CLOSE` intents evaluated by risk;
  5. **entries:** call the strategy, evaluate each proposal with `RiskPolicy` on the ledger snapshot, and submit what is allowed with an `ExitPlan`. The simulated broker acknowledges immediately. Orders submitted now can fill only from the next bar.
- **`BacktestResult`** holds:
  - every order and fill;
  - every risk assessment (with its reasons);
  - an equity point per processed bar (realized and unrealized P&L);
  - the final ledger snapshot;
  - how many bars were skipped as outside the regular session.

  Metrics are not computed here (`backtest-metrics-report`).
- **Deterministic:** the same inputs give the same result, with no randomness or wall-clock time.

## Capabilities

### New Capabilities
- `backtest-runner`: the strategy port, event order per bar, attached stops, exit reconciliation, sessions, the result trace.

### Modified Capabilities
- None.

## Impact

- New: `backtest/strategy.py`, `backtest/runner.py`. Tests: `tests/unit/backtest/` with small scripted strategies written in the tests (real classes, not mocks).
- No new dependency and no network. No CLI yet: the first run with real data comes with `first-strategy-hypothesis`.
