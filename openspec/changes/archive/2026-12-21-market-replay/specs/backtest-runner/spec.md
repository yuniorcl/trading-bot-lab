## ADDED Requirements

### Requirement: The per-bar loop is a steppable session
The runner's loop SHALL be exposed as a `BacktestSession` with:
- `process(bar)`, applying the fixed per-bar order;
- `submit_manual(symbol, proposal)`;
- `flatten(symbol)`;
- `result()`.

The strategy SHALL be optional. `run_backtest` SHALL be a loop of `process` over the sorted bars, followed by `result()`, with unchanged behaviour.

#### Scenario: Unchanged results
- **WHEN** the existing runner scenarios run through `run_backtest` built on the session
- **THEN** every result is the same as before the refactor
