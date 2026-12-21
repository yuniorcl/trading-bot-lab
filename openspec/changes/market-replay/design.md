## Context

`run_backtest` builds a private `_Run` that owns the ledger, the clock, plans, history and the trace, and processes each bar in a fixed order (backtest-runner D1). Manual intents already exist as `Origin.manual()` and risk treats them like any other entry. The hybrid rule has `handoff()`.

## Goals / Non-Goals

**Goals:**
- One engine for backtest and replay.
- Manual entries through the same risk and exits.
- A view that cannot show the future.
- A usable terminal CLI.

**Non-Goals:**
- Streamlit and charts (next change).
- Broker failure scenarios (phase 5).
- Editing an exit plan after entry: only flatten.
- Several symbols at the same time in the CLI: the session supports them, the CLI shows the watchlist symbols in time order.

## Decisions

### D1. `BacktestSession` is the runner, made public
`_Run` becomes `BacktestSession` and its loop body becomes `process(bar)`. `run_backtest(bars, …)` sorts the bars, processes each one and returns `result()`. Behaviour is unchanged, and the existing runner tests prove it.

Replay drives the same session one bar at a time. There is no second loop.

### D2. Manual entry between bars
`submit_manual(symbol, proposal)` is called between two `process` calls:
- the decision time is the virtual clock: `available_at` of the last processed bar;
- the reference price is that symbol's last close;
- the intent's origin is MANUAL, with no signal;
- risk evaluates it on the ledger snapshot and the assessment goes to the trace;
- if it is allowed, the order is submitted with an `ExitPlan` and fills from the next bar.

A manual proposal for a symbol with no processed bar yet is refused with a reason. The CLI builds the proposal:
- MARKET order;
- the given quantity and stop;
- targets, breakeven and `exit_by` from the strategy config, or the Lower High defaults when replay runs without a strategy.

### D3. Flatten
`flatten(symbol)`:
- cancels the working exits of the position's plan and removes the plan;
- cancels any working entry in that symbol;
- submits a MARKET CLOSE for the whole position through risk;
- the close fills on the next bar.

### D4. Replay controller
`Replay(session, bars)` keeps an index into the sorted bars:
- `step(n)` processes the next `n` bars;
- `until(instant)` processes bars while `available_at ≤ instant`;
- `to_end()` processes the rest;
- `view()` builds a `ReplayView` from the session and the bars processed so far.

Events since the last view are the new assessments and fills.

### D5. Strategy optional
The session accepts a `Strategy` or `None`. `None` means no automatic entries; manual entries still work. With a strategy, bot entries and manual entries coexist, and risk forbids a second position in the same symbol.

### D6. CLI as a thin shell
`ReplayShell` parses one command per line and prints a text view. It reads from a stream, so tests drive it with a list of lines and no TTY. `make replay` runs it interactively in the container, with no network.

Every printed view starts with `SIMULACIÓN`, along with feed, day and the strategy, or "manual only". Invalid commands print a usage line and change nothing.

## Risks / Trade-offs

- [The refactor could change backtest results] → all runner, metrics and CLI tests must pass unchanged. A test also compares a replay stepped one bar at a time with `run_backtest` on the same input.
- [A manual entry decided between bars uses the last close] → it is the only price known then, and it fills at the next open with adverse cost, the same as the bot.

## Migration Plan

`run_backtest` keeps its signature, and nothing else changes for callers.

## Open Questions

None blocking. For approval:
- D1: refactor the runner into a session, so replay and backtest share one loop.
- D2: manual entries between bars, filled from the next bar, with the same exits.
- D3: flatten = cancel the exits and close at market.
