## Why

The first backtest over the tutor's plays (207 symbol-days, October–December 2026) stopped with `stop_loss 8.2692 is not a multiple of the minimum price increment 0.01`. SIP bars can carry sub-penny highs (8.2592), and the strategy added 0.01 to them, giving a price no order can carry. One bad stop aborted the whole run.

## What Changes

- New domain helper `round_up_to_increment(price)`: the lowest valid order price at or above `price` ($0.01 from $1.00, $0.0001 below).
- Lower High SHORT rounds its stop up with it. For a short this is the conservative direction. A stop that was already valid does not change, so earlier results stand.

## Capabilities

### Modified Capabilities
- `lower-high-short`: the stop is rounded up to the minimum price increment.

## Impact

- `domain/trading.py`, `strategies/lower_high_short.py` and their tests. No configuration change; strategy version stays 0.1.0 because valid inputs behave the same and the old behaviour could not produce a result.
