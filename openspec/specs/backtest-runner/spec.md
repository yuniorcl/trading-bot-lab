# backtest-runner Specification

## Purpose
Deterministic replay of closed regular-session bars through the strategy port, risk, orders, the conservative fill model, the ledger and the hybrid exit rule. The order of work per bar is fixed, stops are attached in the entry bar, DAY orders expire at session change, and the result trace has orders, fills, assessments and equity.
## Requirements
### Requirement: Strategy port receives only known data
A `Strategy` SHALL expose `strategy_id`, `version` and `on_bar(bar, history)`. The runner SHALL pass as `history` only that symbol's bars whose `available_at` is at or before the current virtual time, and SHALL call `on_bar` once per processed bar, after fills, exits and marks.

#### Scenario: No future bars in history
- **WHEN** a strategy records the history it receives on each call
- **THEN** no bar in it has `available_at` after the bar being processed

### Requirement: Entries go through risk and fill from the next bar
Each `EntryProposal` SHALL become a `Signal` and an OPEN `OrderIntent`:
- origin from the signal;
- `decided_at` and `submitted_at` equal to the current virtual time;
- deterministic ids.

It SHALL be evaluated by `RiskPolicy` on the ledger snapshot with the run's costs. Only an ALLOW SHALL be submitted, for the authorised quantity, and acknowledged. Every assessment SHALL be kept in the result.

#### Scenario: Allowed entry fills on the next bar
- **WHEN** the strategy proposes a MARKET long on bar 1 and risk allows 44 shares
- **THEN** the order fills on bar 2 at bar 2's open with adverse cost, and never on bar 1

#### Scenario: Rejected entry
- **WHEN** risk rejects a proposal
- **THEN** no order is submitted and the result keeps the assessment with its reasons

### Requirement: Entries carry an attached protective stop
When an entry fills, the runner SHALL submit the plan's STOP for the filled quantity, active from that same bar, and SHALL evaluate it on that bar right after the entry.

#### Scenario: Stopped in the entry bar
- **WHEN** a long entry fills on a bar whose low reaches the plan stop
- **THEN** the stop also fills on that bar and the position is flat

### Requirement: Exits follow the hybrid rule without overselling
After fills and marks, the runner SHALL step each plan, with the bar's close as mark, and reconcile its working exit orders with the desired ones: keep the identical ones, cancel those that differ or are no longer desired, and submit the missing ones as CLOSE intents through risk. The pending closes SHALL never exceed the position.

#### Scenario: First target then breakeven
- **WHEN** a long of 100 at 5.00 (stop 4.80, targets 1R × 0.5 and 2R × 0.5, breakeven at entry) closes a bar at 5.21, and TARGET_1 fills on the next bar
- **THEN** the stop is replaced by a stop of 50 at 5.00

#### Scenario: Time exit
- **WHEN** the plan's `exit_by` is reached with shares open
- **THEN** the working stop is cancelled and a MARKET exit for the remaining quantity is submitted

### Requirement: Marks and the daily latch are conservative
The ledger SHALL mark each open position at the bar's adverse extreme. If the snapshot reaches the daily loss limit, the ledger SHALL latch, and later entries that session SHALL be rejected.

#### Scenario: Latch stops new entries
- **WHEN** realized losses reach the daily limit
- **THEN** later proposals in the session are rejected and protective exits still work

### Requirement: Sessions, regular hours and expiry
Bars outside the regular session SHALL be skipped and counted, except premarket bars (04:00–09:30 ET) when the run has premarket enabled. After-hours bars SHALL always be skipped. On a new session day the runner SHALL:
- expire every working order;
- start a new ledger session;
- suspend the plans of positions still open.

#### Scenario: Premarket bar
- **WHEN** premarket is not enabled and a bar opens at 13:00 UTC in winter (08:00 ET)
- **THEN** it is skipped, counted, and the strategy is not called

#### Scenario: Premarket bar with premarket enabled
- **WHEN** premarket is enabled and a bar opens at 08:00 ET
- **THEN** the strategy is called with it, and the bar belongs to that day's session

#### Scenario: After-hours bar
- **WHEN** premarket is enabled and a bar opens at 16:30 ET
- **THEN** it is skipped and counted

#### Scenario: Next day
- **WHEN** an entry order is still working at the end of a day and the first bar of the next day arrives
- **THEN** the order is EXPIRED and the ledger session is the new day

### Requirement: Result trace and determinism
`BacktestResult` SHALL hold:
- every order;
- every fill;
- every assessment;
- one equity point per processed bar (time, realized net total and unrealized P&L at the close);
- the final snapshot;
- the count of skipped bars;
- the count of entries proposed (by the strategy or manually);
- the time each terminal order ended: the bar close of its last fill, or the virtual time of its cancellation or expiry.

Running the same inputs twice SHALL give equal results.

#### Scenario: Same run twice
- **WHEN** the same bars, strategy and configuration run twice
- **THEN** both results are equal

#### Scenario: Proposals are counted
- **WHEN** the strategy proposes one entry and risk allows it
- **THEN** the result counts 1 proposed entry and the run has 1 entry order

#### Scenario: End times
- **WHEN** an entry fills on the bar closing at 14:32 UTC and its stop is replaced at 14:33 UTC
- **THEN** the entry ended at 14:32 and the stop at 14:33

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

### Requirement: Premarket execution is conservative
On premarket bars the runner SHALL:
- turn a MARKET order into a LIMIT at the decision bar's close plus the configured offset for a BUY (rounded up to a valid tick), or minus it for a SELL (rounded down);
- cancel an entry LIMIT created this way if the next bar does not fill it;
- never submit a STOP order;
- fill with the premarket spread, slippage and volume participation.

#### Scenario: Market entry becomes a marketable limit
- **WHEN** a SELL MARKET entry is decided on a premarket bar that closes at 4.00, with an offset of 50 bps
- **THEN** the order submitted is a SELL LIMIT at 3.98

#### Scenario: Unfilled premarket entry is cancelled
- **WHEN** that SELL LIMIT at 3.98 is not reached by the next bar
- **THEN** it is CANCELLED and no position opens

#### Scenario: Premarket costs
- **WHEN** a premarket fill and a regular fill happen at the same price and quantity
- **THEN** the premarket one carries the higher premarket slippage and may use at most the premarket share of the bar's volume

### Requirement: Premarket protective stop is mental
In premarket, the stop of an open position SHALL trigger when a bar reaches it (high ≥ stop for a short, low ≤ stop for a long), including the entry bar. From the next bar, a CLOSE marketable LIMIT for the open quantity SHALL be working, re-priced at each bar's close until the position is flat. On the first regular bar the native STOP SHALL be attached; a stop already triggered SHALL close at MARKET.

#### Scenario: Stop reached in premarket
- **WHEN** a short with stop 4.20 is open and a premarket bar has a high of 4.25
- **THEN** no STOP fill happens on that bar, and a BUY LIMIT close at the bar's close plus the offset works from the next bar

#### Scenario: Loss beyond 1R
- **WHEN** the next bar opens far above the limit and the close does not fill
- **THEN** the close is re-priced on the following bar, and the trade can end below −1R

#### Scenario: Handover at the open
- **WHEN** a short opened in premarket is still open, with its stop not triggered, at the 09:30 bar
- **THEN** a native STOP at the plan's stop is attached on that bar

