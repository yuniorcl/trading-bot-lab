# fill-model Specification

## Purpose
Conservative simulation of working orders on one closed bar: limits fill only when traded through, stops fill with adverse cost (including gaps), stops and market orders go first, fills share a volume participation cap, explicit fees go in the fill commission, and earlier bars are never used.
## Requirements
### Requirement: Market orders fill at the open with adverse cost
A working MARKET order SHALL fill at the bar's open plus the adverse cost for a buy, or minus it for a sell.

#### Scenario: Market buy
- **WHEN** a MARKET BUY of 100 is evaluated on the bar
- **THEN** it fills 100 at 5.3159 with commission 1.00

### Requirement: Limit orders fill only when traded through
A resting LIMIT SHALL fill at its limit price only if the bar trades strictly through it. A LIMIT that is marketable at the open SHALL fill at the open with adverse cost, never worse than the limit.

#### Scenario: Buy limit traded through
- **WHEN** a LIMIT BUY at 5.20 is evaluated
- **THEN** it fills at 5.20

#### Scenario: Touch only
- **WHEN** a LIMIT BUY at 5.10, the bar's low, is evaluated
- **THEN** nothing fills

#### Scenario: Marketable sell limit at the open
- **WHEN** a LIMIT SELL at 5.25 is evaluated
- **THEN** it fills at 5.2841, the open minus the adverse cost, which is better than the limit

### Requirement: Stop orders fill with adverse cost, including gaps
A STOP SHALL trigger when the bar reaches it. It SHALL fill at the stop with adverse cost, or at the open with adverse cost when the open is already beyond the stop.

#### Scenario: Sell stop reached
- **WHEN** a STOP SELL at 5.15 is evaluated
- **THEN** it fills at 5.13455

#### Scenario: Gap through a sell stop
- **WHEN** a STOP SELL at 5.40 is evaluated
- **THEN** it fills at 5.2841, the open minus the adverse cost

#### Scenario: STOP_LIMIT
- **WHEN** a STOP_LIMIT order is evaluated
- **THEN** `FillModelError` is raised

### Requirement: Volume is shared and stops go first
Fills of one bar SHALL share a budget of `floor(volume × participation / 100)` shares. STOP and MARKET orders SHALL be evaluated before LIMIT orders. A bar with volume 0 SHALL fill nothing.

#### Scenario: Partial fill by participation
- **WHEN** a MARKET BUY of 100 is evaluated on the bar with volume 500
- **THEN** it fills 50

#### Scenario: Stop wins the volume
- **WHEN** a LIMIT SELL of 40 at 5.25 and a STOP SELL of 40 at 5.15 are evaluated on the bar with volume 500
- **THEN** the stop fills 40 and the limit fills 10

#### Scenario: No volume
- **WHEN** any order is evaluated on a bar with volume 0
- **THEN** nothing fills

### Requirement: Fees are explicit in the fill commission
A fill's commission SHALL be:
- the increase of the order's commission, `max(minimum, per-share × filled)`, so partial fills never pay the minimum twice;
- plus the regulatory fee on sells;
- plus the locate on short entries (SELL OPEN).

#### Scenario: Short entry
- **WHEN** a MARKET SELL OPEN of 100 is evaluated
- **THEN** it fills at 5.2841 with commission 1.00 + 0.03 + 5.2841 = 6.3141

#### Scenario: Second partial fill
- **WHEN** an order already filled 50 (commission 1.00 paid) fills 250 more
- **THEN** that fill's commission is 1.50 − 1.00 = 0.50

### Requirement: Fills never use the past or invent data
An order SHALL fill only on bars that open at or after its submission. An earlier bar SHALL raise `FillModelError`, as SHALL an order for another symbol or one that is not ACCEPTED or PARTIALLY_FILLED. `filled_at` SHALL be the bar's close, and the fill id SHALL be the client order id plus the bar's open time.

#### Scenario: Bar before submission
- **WHEN** an order submitted at 14:46 UTC is evaluated on the bar that opened at 14:45
- **THEN** `FillModelError` is raised

#### Scenario: Fill identity
- **WHEN** order `run1-0001` fills on the bar that opened at 2026-12-18 14:47 UTC
- **THEN** the fill id is `run1-0001-20261218T1447` and `filled_at` is 14:48 UTC

