# position-accounting Specification

## Purpose
A position is kept as FIFO lots so that realized and unrealized P&L are exact in Decimal. Adding in the opposite direction and reducing past zero (reversals) are refused.
## Requirements
### Requirement: Position keeps FIFO lots and exact P&L
A `Position` SHALL hold a symbol, a direction and FIFO lots of positive whole quantity and positive Decimal price. It SHALL expose:
- `quantity`, the sum of the lots;
- `cost_basis`, the sum of quantity × price;
- `average_entry`, the cost basis divided by the quantity;
- `unrealized(mark)`, which is `(mark × qty − cost_basis)` for a long and `(cost_basis − mark × qty)` for a short.

#### Scenario: Two entry fills
- **WHEN** a long receives 40 at 5.25 and 8 at 5.26
- **THEN** quantity is 48, cost basis is 252.08 and the unrealized P&L at 5.30 is 2.32

### Requirement: Closing consumes lots FIFO and refuses reversals
Adding to a position SHALL require the same direction. Reducing it SHALL consume lots oldest first and return the realized gross P&L: `(exit − lot price) × qty` for a long and `(lot price − exit) × qty` for a short. A reduction larger than the quantity SHALL be refused, and a reduction to zero SHALL leave a flat position (quantity 0).

#### Scenario: Partial close across lots
- **WHEN** a long holding lots 40 at 5.25 and 8 at 5.26 sells 44 at 5.50
- **THEN** realized gross is 40 × 0.25 + 4 × 0.24 = 10.96, and lots 4 at 5.26 remain

#### Scenario: Short closed at a loss
- **WHEN** a short of 50 at 4.00 buys back 50 at 4.10
- **THEN** realized gross is −5.00 and the position is flat

#### Scenario: Crossing zero
- **WHEN** a reduction exceeds the open quantity
- **THEN** it is refused and the position is unchanged

#### Scenario: Opposite direction
- **WHEN** a short lot is added to a long position
- **THEN** it is refused

