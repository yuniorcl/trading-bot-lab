# hybrid-exit-rule Specification

## Purpose
Pure exit management for a position, opened by a strategy or by hand. An exit plan with an absolute stop, targets in R, a time exit and optional breakeven is turned, step by step, into the exit orders that should be working. Their total never exceeds the observed position. The rule suspends on divergence and supports handoff.
## Requirements
### Requirement: Exit plan is validated when armed
An `ExitPlan` SHALL require all of the following:
- a valid symbol and a `Direction`;
- a positive Decimal stop that is a valid order price;
- 1 to 5 targets with strictly increasing positive R multiples and fractions in (0, 1] that add up to at most 1;
- a positive int `max_quantity`;
- a UTC `exit_by`;
- a `BreakevenMode`;
- a valid `plan_id` and version.

Any violation SHALL raise `InvalidExitPlanError`.

#### Scenario: Fractions above 100 %
- **WHEN** targets are 1R at 0.6 and 2R at 0.5
- **THEN** the plan is refused

#### Scenario: Unordered targets
- **WHEN** targets are 2R and then 1R
- **THEN** the plan is refused

### Requirement: Desired exits never exceed the position
At every step the desired stop quantity plus the quantities of every desired exit SHALL be at most the observed position quantity. No desired order SHALL have a quantity below 1.

#### Scenario: Stop covers the filled entry
- **WHEN** a long plan (stop 4.80, targets 1R × 0.5 and 2R × 0.5) observes an entry fully filled for 100 at 5.00 and a mark of 5.05
- **THEN** the desired orders are one stop of 100 at 4.80 and no exits, and the status is ACTIVE

#### Scenario: Partial entry still working
- **WHEN** the entry has filled 40 and is still working, and the mark is above the 1R price
- **THEN** only a stop of 40 at 4.80 is desired and no target triggers

### Requirement: Targets trigger as simulated OCO
When the entry order has ended, R SHALL be `|average entry − stop|`. Target `i` SHALL be priced at `entry ± kᵢ·R`, rounded to the tick toward the entry, with quantity `floor(entry_filled × fractionᵢ)`; the last target takes the rest when the fractions add up to 1.

When the mark reaches the next untriggered target:
- that target SHALL be triggered and a LIMIT exit for its unfilled quantity SHALL be desired at its price;
- the stop SHALL cover the remaining quantity minus the unfilled triggered quantities.

#### Scenario: First target triggers
- **WHEN** the long of 100 at 5.00 (R 0.20) sees a mark of 5.21
- **THEN** the desired orders are a stop of 50 at 4.80 and a TARGET_1 limit exit of 50 at 5.20

#### Scenario: Rounding toward the entry
- **WHEN** the average entry is 5.003 with stop 4.80 (R 0.203)
- **THEN** the 1R target price is 5.20, not 5.21

#### Scenario: Odd quantity
- **WHEN** the entry filled 99 with targets 0.5 and 0.5
- **THEN** TARGET_1 has 49 and TARGET_2 has 50

#### Scenario: Short targets
- **WHEN** a short of 100 at 5.00 with stop 5.20 sees a mark of 4.79
- **THEN** a TARGET_1 limit exit of 50 at 4.80 is desired and the stop covers 50 at 5.20

### Requirement: Breach of the stop converts unfilled targets to market
If a triggered target is still unfilled and the mark reaches the current stop (at or below it for a long, at or above it for a short), the rule SHALL replace that target's unfilled quantity with a MARKET exit tagged `STOP_BREACH`.

#### Scenario: Target not filled and price collapses
- **WHEN** TARGET_1 (50) is triggered but unfilled and the mark falls to 4.79
- **THEN** the desired orders are a stop of 50 at 4.80 and a STOP_BREACH market exit of 50

### Requirement: Stop only moves toward protection
The stop SHALL never move away from protection. With `BreakevenMode.ENTRY_PRICE`, once TARGET_1 has filled completely, the stop SHALL become the average entry rounded to the tick on the protective side, if that is more protective.

#### Scenario: Breakeven after the partial
- **WHEN** TARGET_1 filled 50 of the long of 100 at 5.00 with breakeven ENTRY_PRICE
- **THEN** the desired stop is 50 at 5.00

#### Scenario: Breakeven never loosens
- **WHEN** a short with average entry 5.003 reaches breakeven
- **THEN** the stop becomes 5.00, rounded down, protective for a short

### Requirement: Time exit closes everything once
When `now ≥ exit_by`, the rule SHALL want exactly one MARKET exit tagged TIME for the observed quantity minus what is already filled by that time exit, and no stop or targets. The status SHALL be EXITING until the position is flat.

#### Scenario: Session end
- **WHEN** `exit_by` is reached with 50 shares left and a stop of 50 working
- **THEN** the only desired order is a TIME market exit of 50

### Requirement: Divergence suspends management but keeps a capped stop
The rule SHALL become SUSPENDED, with a reason, when any of these happens:
- the observed quantity differs from entry filled minus every exit fill;
- the observed direction differs from the plan;
- the entry filled exceeds `max_quantity`;
- R is not positive.

While SUSPENDED the rule SHALL want only the protective stop at its current price, capped at the observed quantity, and none if the direction differs.

#### Scenario: Manual partial close outside the plan
- **WHEN** the plan expects 100 but the observed position is 70
- **THEN** the status is SUSPENDED and the desired order is a stop of 70 at the current stop price

#### Scenario: Stop on the wrong side
- **WHEN** a long entry fills at 4.70 with a plan stop of 4.80
- **THEN** the status is SUSPENDED and no target is ever triggered

### Requirement: Done and handoff want no orders
When the position is flat after the plan's own fills, the status SHALL be DONE. `handoff(progress)` SHALL set HANDED_OFF. Both are terminal and want no working orders. A plan that is ARMED with no fill wants no orders.

#### Scenario: Handoff
- **WHEN** the user hands off an ACTIVE plan
- **THEN** every later step wants no orders and the status stays HANDED_OFF

#### Scenario: Stop fills
- **WHEN** the stop fills the whole remaining quantity
- **THEN** the status is DONE

### Requirement: Steps are deterministic
`step` SHALL be pure: the same plan, progress and observation always give the same progress and decision, and calling it again with its own output progress and the same observation SHALL give the same decision. The observation SHALL require a UTC time and a positive Decimal mark.

#### Scenario: Repeated step
- **WHEN** a step is repeated with its own output progress and the same observation
- **THEN** the desired orders are identical

