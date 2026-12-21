# daily-loss-guard Specification

## Purpose
Measure the day's real loss to latch the daily limit, and the committed worst-case loss to bound new entries, without counting any loss twice.
## Requirements
### Requirement: Day loss measures what is really lost
The day loss SHALL be `−realized_net_today + Σ over open positions of max(0, adverse move at the conservative mark × quantity + estimated exit costs)`. The adverse move is `average_entry − mark` for a long and `mark − average_entry` for a short. Exit costs are slippage at the mark, one commission (at least the minimum) and the sell fee when the exit is a sell, or 0 when costs are unknown. The policy SHALL report `should_latch` when the day loss is at or above `daily_loss_limit`.

#### Scenario: Realized loss and a position under water
- **WHEN** realized net today is −20 and a long of 48 at 5.25 is marked at 5.10, with no costs
- **THEN** the day loss is 27.20 and `should_latch` is false

#### Scenario: Limit reached
- **WHEN** the day loss reaches 35
- **THEN** `should_latch` is true and every new entry is REJECT

#### Scenario: Gains offset losses
- **WHEN** realized net today is +10 and no position is open
- **THEN** the day loss is −10 and the headroom is 45

#### Scenario: Pending reserves do not latch
- **WHEN** pending entries reserve 30 of risk and nothing was lost
- **THEN** the day loss is 0 and `should_latch` is false

### Requirement: Headroom counts the worst case once
The committed loss SHALL be `−realized_net_today + Σ over open positions of max(0, worst move × quantity + estimated exit costs) + Σ reserved risk of pending entries`. The worst move is `average_entry − min(stop, mark)` for a long and `max(stop, mark) − average_entry` for a short. The headroom for a new entry SHALL be `daily_loss_limit − committed loss`, and it caps the per-trade budget.

#### Scenario: Open position at its stop distance
- **WHEN** a long of 48 at 5.25 with stop 5.00 is open, marked at 5.20, nothing is realized and costs are zero
- **THEN** the committed loss is 12.00 (the stop distance), not 12.00 + 2.40, and the headroom is 23.00

#### Scenario: Price gapped through the stop
- **WHEN** the same long is marked at 4.90
- **THEN** the worst move uses the mark: the committed loss is 16.80

#### Scenario: Stop at breakeven or beyond
- **WHEN** a long's stop has been moved to its average entry or above
- **THEN** that position commits no loss (0, before exit costs)

#### Scenario: Headroom limits the budget
- **WHEN** the committed loss is 28
- **THEN** a new entry's budget is 7, not 15

