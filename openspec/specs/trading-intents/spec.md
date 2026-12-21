# trading-intents Specification

## Purpose
Express what a strategy decides (Signal), what the lab asks to trade (OrderIntent, with its origin) and what risk authorises (RiskDecision), each valid by construction.
## Requirements
### Requirement: Signal records a strategy decision without lookahead
A `Signal` SHALL hold a `signal_id` (1–64 characters from `[A-Za-z0-9._-]`), the strategy id, the strategy version, the symbol (matching the `MarketBar` symbol rule), the direction (LONG or SHORT), `decision_at`, `data_as_of` and the evidence as a tuple of text key/value pairs with non-empty keys. Both times SHALL be UTC, and `data_as_of` SHALL NOT be after `decision_at`. The strategy id and version SHALL be non-empty.

#### Scenario: Valid signal
- **WHEN** a signal is built with `data_as_of` equal to or before `decision_at`
- **THEN** it is created with its evidence kept in the given order

#### Scenario: Decision based on future data
- **WHEN** `data_as_of` is after `decision_at`
- **THEN** creation fails with an error naming the lookahead

#### Scenario: Non-UTC time
- **WHEN** `decision_at` or `data_as_of` is naive or not UTC
- **THEN** creation fails

### Requirement: Order intent is valid by construction
An `OrderIntent` SHALL hold a `client_order_id` (1–64 characters from `[A-Za-z0-9._-]`), a symbol, a side (BUY or SELL), a purpose (OPEN or CLOSE), a positive whole-share quantity, an order type, an `Origin` and the time in force `DAY`. The type SHALL determine which prices are present:
- MARKET: no limit and no stop price;
- LIMIT: a limit price only;
- STOP: a stop price only;
- STOP_LIMIT: both.

Prices SHALL be positive multiples of $0.01 when at or above $1.00, and of $0.0001 below $1.00. The quantity SHALL be a whole number of shares and not a boolean.

#### Scenario: Valid limit entry
- **WHEN** a BUY OPEN LIMIT intent of 100 shares at 5.25 with stop loss 5.00 is built
- **THEN** it is created

#### Scenario: Prices that do not match the order type
- **WHEN** a MARKET intent has a limit price, or a LIMIT intent has no limit price
- **THEN** creation fails

#### Scenario: Sub-penny price at or above one dollar
- **WHEN** a limit price is 5.255
- **THEN** creation fails with an error about the minimum price increment

#### Scenario: Sub-penny price below one dollar
- **WHEN** a limit price is 0.5525
- **THEN** it is accepted

#### Scenario: Invalid quantity or identifier
- **WHEN** the quantity is zero, negative, a boolean or not an integer, or the client order id is empty or contains a space
- **THEN** creation fails

### Requirement: Entry intents carry a protective stop on the correct side
An OPEN intent SHALL have a `stop_loss` price that follows the same increment rule. When the intent has an entry price (the limit price, or else the stop price), `stop_loss` SHALL be below it for a BUY and above it for a SELL. A CLOSE intent SHALL NOT have a `stop_loss`.

#### Scenario: Entry without a stop
- **WHEN** an OPEN intent has no `stop_loss`
- **THEN** creation fails

#### Scenario: Long stop above the entry
- **WHEN** a BUY OPEN LIMIT at 5.25 has stop loss 5.30
- **THEN** creation fails with an error naming the stop side

#### Scenario: Short stop below the entry
- **WHEN** a SELL OPEN LIMIT at 5.25 has stop loss 5.20
- **THEN** creation fails

#### Scenario: Close intent with a stop
- **WHEN** a CLOSE intent has a `stop_loss`
- **THEN** creation fails

### Requirement: Every intent records its origin
An `OrderIntent` SHALL carry an `Origin` that is one of:
- STRATEGY: a non-empty strategy id and version, plus an optional `signal_id` that follows the identifier rule;
- MANUAL: no strategy id, version or signal id.

An OPEN intent with a STRATEGY origin SHALL carry the `signal_id` of the signal it comes from. `Origin.from_signal` SHALL build the origin from a signal. A CLOSE intent from a strategy MAY omit the signal, for example a protective exit rule. An order SHALL expose its intent's origin.

#### Scenario: Strategy entry traced to its signal
- **WHEN** an OPEN intent is built with `Origin.from_signal(signal)`
- **THEN** its origin holds the signal's strategy id, version and signal id

#### Scenario: Strategy entry without a signal
- **WHEN** an OPEN intent has a STRATEGY origin with no `signal_id`
- **THEN** creation fails

#### Scenario: Manual intent
- **WHEN** an intent has a MANUAL origin
- **THEN** it is created with no strategy or signal, and a MANUAL origin that names a strategy or signal is rejected

#### Scenario: Missing origin
- **WHEN** an intent has no origin
- **THEN** creation fails

### Requirement: Risk decision is either ALLOW or REJECT
A `RiskDecision` SHALL name the `client_order_id` it decides on, the `decided_at` time (UTC) and an outcome:
- ALLOW: the authorised quantity is between 1 and the requested quantity;
- REJECT: the authorised quantity is 0 and the decision has at least one non-empty reason.

#### Scenario: Partial authorisation
- **WHEN** risk allows 60 of 100 requested shares
- **THEN** the decision is created with authorised quantity 60

#### Scenario: Allow beyond the request
- **WHEN** an ALLOW decision authorises more than requested, or zero
- **THEN** creation fails

#### Scenario: Reject without a reason
- **WHEN** a REJECT decision has no reason
- **THEN** creation fails

