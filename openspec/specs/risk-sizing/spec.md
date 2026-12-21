# risk-sizing Specification

## Purpose
Decide, from explicit inputs, whether an order may be placed and for how many shares: size by the risk budget after costs, cap by exposure and position size, reject with every reason, and let protective closes through.
## Requirements
### Requirement: Risk limits come from the validated risk config
`RiskLimits.from_config` SHALL copy the limits from `RiskConfig`. It SHALL fail if `allow_average_down`, `allow_add_to_position` or `allow_reversal` is true, or if `require_stop_plan`, `reserve_pending_entry_risk` or any `block_on_*` flag is false, because the MVP does not implement those modes.

#### Scenario: Default config
- **WHEN** `config/risk.yaml` is loaded and converted
- **THEN** the limits are equity 3000, 15 per trade, 35 per day, 2 symbols, maximum price 8, exposure multiple 1 and position fraction 0.25

#### Scenario: Unsupported switch
- **WHEN** the config sets `allow_add_to_position: true`
- **THEN** conversion fails, naming the switch

### Requirement: Entries are sized from the risk budget after costs
For an OPEN intent with known costs, the policy SHALL compute:
- the entry price `E`: limit, else stop, else the reference price;
- the per-share risk `r = |E − stop| + E × bps/10000 + stop × bps/10000 + 2 × commission_per_share + regulatory fee per share`, plus the locate cost for a short;
- the fixed costs `F = 2 × min_commission_per_order`;
- the budget `B = min(max_risk_per_trade, daily headroom)`.

It SHALL authorise `min(requested, floor((B − F)/r), floor(exposure room / E), floor(equity × max_position_equity_fraction / E))`, where exposure room = `equity × multiple − Σ open qty × mark − Σ pending qty × entry_price`. It SHALL return ALLOW with that quantity when it is at least 1, otherwise REJECT naming the cap that bound. The assessment SHALL report the reserved risk `q × r + F` and a breakdown of every value.

#### Scenario: Worked example
- **WHEN** a LONG LIMIT entry at 5.25 with stop 5.00 requests 1000 shares on a fresh day with equity 3000, assuming commission 0.005/share, minimum 1.00/order, slippage 10 bps and fee 0.0002/share
- **THEN** it is ALLOW for 48 shares with per-share risk 0.27045, fixed costs 2.00 and reserved risk 14.98160

#### Scenario: Request below the risk size
- **WHEN** the same entry requests 20 shares
- **THEN** it is ALLOW for 20 shares, with reserved risk 20 × 0.27045 + 2.00

#### Scenario: Exposure caps the size
- **WHEN** the risk size exceeds what the remaining exposure room allows
- **THEN** the exposure size is authorised and the breakdown names exposure as the binding cap

#### Scenario: Position cap
- **WHEN** a LONG LIMIT entry at 1.00 with stop 0.99 would size to more shares than 25 % of equity allows
- **THEN** it is ALLOW for `floor(equity × 0.25 / 1.00)` shares, with the position cap named as the binding cap

#### Scenario: Budget does not cover fixed costs or one share
- **WHEN** the budget minus fixed costs is below one share's risk
- **THEN** the decision is REJECT naming the risk budget

#### Scenario: MARKET entry
- **WHEN** a MARKET entry has a positive reference price and a stop on the protective side of it
- **THEN** it is sized from the reference price; without a reference price, or with the stop on the wrong side, it is REJECT

### Requirement: Entry gates reject with every reason
An OPEN intent SHALL be rejected, with one reason per failing gate, when any of these holds:
- the daily loss is latched, or the current day loss reaches the limit;
- the order state is unknown, or the data is stale;
- the costs are unknown;
- the entry price is above `max_symbol_price`;
- the symbol already has an open position or a pending entry;
- the distinct symbols among open positions and pending entries already reach `max_concurrent_symbols`;
- for a short, the availability is not AVAILABLE or the locate cost is unknown.

#### Scenario: Unknown costs
- **WHEN** an entry is evaluated with no `CostEstimate`
- **THEN** it is REJECT with a reason about unknown costs

#### Scenario: Several failures at once
- **WHEN** an entry has unknown costs, a price of 9.00 and stale data
- **THEN** the REJECT lists all three reasons

#### Scenario: Third symbol
- **WHEN** two other symbols are open or pending and an entry for a third symbol is evaluated
- **THEN** it is REJECT

#### Scenario: Adding to a symbol
- **WHEN** the symbol already has an open position or a pending entry
- **THEN** a new entry for it is REJECT (no adding, no averaging down, no reversal)

#### Scenario: Short with unknown availability
- **WHEN** a SHORT entry is evaluated with availability UNKNOWN
- **THEN** it is REJECT

### Requirement: Close intents only reduce, even when blocked
A CLOSE intent SHALL be ALLOW for its requested quantity when an open position exists in the intent's direction and `requested ≤ open quantity − pending close quantity`, even if the daily loss is latched, the order state is unknown or the data is stale. Otherwise it SHALL be REJECT. A close reserves no risk and needs no costs.

#### Scenario: Protective close while latched
- **WHEN** the daily loss is latched and a CLOSE for 30 of 48 open shares is evaluated
- **THEN** it is ALLOW for 30

#### Scenario: Close larger than the position
- **WHEN** a CLOSE requests more than the open quantity minus pending closes
- **THEN** it is REJECT as a reversal

#### Scenario: Close without a position
- **WHEN** a CLOSE is evaluated for a symbol with no open position in that direction
- **THEN** it is REJECT

