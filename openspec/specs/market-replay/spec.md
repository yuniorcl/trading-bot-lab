# market-replay Specification

## Purpose
Bar-by-bar replay of stored history on the same session as the backtest: it advances only on command and its view never shows the future. Manual entries and flatten go through the same risk and exits, the bot can be on or off, and an interactive CLI shows a SIMULACIÓN banner on every view.
## Requirements
### Requirement: Replay advances only on command and never shows the future
The replay SHALL process bars only on `step(n)`, `until(instant)` or `to_end()`, using the same session as the backtest. Its view SHALL contain only bars already processed.

#### Scenario: Step by step
- **WHEN** a replay of 10 bars does `step(3)`
- **THEN** the view's current bar is the 3rd, and the view holds 3 bars and no later one

#### Scenario: Until an instant
- **WHEN** `until(10:00 ET)` is called on bars from 09:30
- **THEN** every bar with `available_at` at or before 10:00 ET is processed, and none after

#### Scenario: Same as the backtest
- **WHEN** the same bars and strategy are replayed one bar at a time to the end
- **THEN** the result equals `run_backtest` on the same input

### Requirement: Manual entries go through risk and the same exits
A manual entry SHALL:
- be decided at the current virtual time;
- have origin MANUAL;
- be evaluated by the risk policy with the symbol's last close as reference;
- if allowed, fill from the next bar with a hybrid exit plan (stop, targets, breakeven, time exit).

#### Scenario: Manual short
- **WHEN** after the bar closing at 5.25 the user enters `short 1000 5.50`
- **THEN** risk sizes it to 37 shares, the order has origin MANUAL, and it fills at the next bar's open with adverse cost

#### Scenario: No bar yet
- **WHEN** a manual entry names a symbol with no processed bar
- **THEN** it is refused with a reason and nothing is submitted

### Requirement: Flatten closes a position at market
`flatten(symbol)` SHALL:
- cancel the working exits of the position's plan;
- cancel any working entry in that symbol;
- submit a MARKET close of the whole position, filling on the next bar.

#### Scenario: Flatten a long
- **WHEN** a long of 44 shares with a working stop is flattened
- **THEN** the stop is CANCELLED, a MARKET sell of 44 is submitted, and after the next bar the position is flat

### Requirement: Bot, manual or both
The replay SHALL run with a configured strategy or with none. Without a strategy, only manual entries SHALL be submitted.

#### Scenario: Manual only
- **WHEN** the replay runs with no strategy over a day where Lower High would trigger
- **THEN** no entry is submitted unless the user enters one

### Requirement: Interactive CLI with a simulation banner
The replay CLI SHALL accept `n [k]`, `until HH:MM`, `end`, `long QTY STOP`, `short QTY STOP`, `flat SYM`, `status`, `save RUN` and `quit`. It SHALL:
- print a view that starts with `SIMULACIÓN` after each command;
- reject an invalid command with a usage line and change nothing;
- on `save`, write the standard report files.

#### Scenario: Invalid command
- **WHEN** the user types `buy now`
- **THEN** a usage line is printed and the replay does not advance

#### Scenario: Save
- **WHEN** after some steps the user types `save practice1`
- **THEN** the six report files of that replay exist in `reports/replays/practice1/`

