## Why

Phase 4 (FR07) asks to replay history bar by bar: advance, pause, jump to an instant, never see the future, and place simulated manual entries. That is how the user will study a session, compare their own decisions with the bot's, and practice hybrid trading before paper.

The backtest already processes one bar at a time. Replay must use **exactly the same code**, or the replay and the backtest would disagree. The roadmap says CLI first; the Streamlit screen is the next change.

## What Changes

- **Steppable session** (`backtest/session.py`). The loop inside `run_backtest` becomes a `BacktestSession` with:
  - `process(bar)`: clock → fills → marks → exits → entries, unchanged;
  - `submit_manual(proposal, symbol)`: a manual entry;
  - `flatten(symbol)`: close a position now;
  - `result()`.

  `run_backtest` becomes a loop over the session, with the same results: every existing runner test must keep passing.
- **Manual entries:**
  - origin MANUAL;
  - decided at the current virtual time, after the last processed bar;
  - evaluated by the same risk policy, with the last close as reference;
  - fill from the next bar;
  - get the same hybrid exit plan (stop, targets, breakeven, time exit), with the defaults of the strategy config unless given.

  `flatten` cancels the position's working exits and sends a MARKET close.
- **Replay controller** (`replay/replay.py`) over the session:
  - `step(n)`, `until(instant)`, `to_end()`;
  - between commands nothing advances, which is the pause;
  - a `ReplayView` of what is known now: current bar and time (ET and UTC), last bars, VWAP, positions, working orders, realized and unrealized P&L, and what happened since the last view (proposals, risk decisions, fills).

  The view never contains a bar not yet processed.
- **Bot on or off:** replay runs with the configured strategy (bot plus manual, hybrid) or with no strategy (manual only).
- **Interactive CLI** `make replay WATCHLIST=… [STRATEGY=…]`. Commands:
  - `n [k]`, `until HH:MM`, `end`;
  - `short QTY STOP`, `long QTY STOP`, `flat SYM`;
  - `status`, `save RUN`, `quit`.

  Every screen starts with **SIMULACIÓN**. `save` writes the usual report.

## Capabilities

### New Capabilities
- `market-replay`: stepping, the view without lookahead, manual entries and flatten, the CLI.

### Modified Capabilities
- `backtest-runner`: the per-bar loop is exposed as a steppable session; `run_backtest` keeps its behaviour.

## Impact

- New: `backtest/session.py`, `replay/` (controller, view, CLI) and their tests.
- Modified: `backtest/runner.py` (thin loop over the session).
- No new dependency and no network.
- Out of scope:
  - the Streamlit screen (`dashboard-readonly`);
  - simulated broker failures such as disconnects and lost acks (phase 5);
  - premarket.
