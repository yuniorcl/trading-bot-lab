# order-lifecycle Specification

## Purpose
Track an authorised order through an explicit status machine where only confirmed fills change the filled quantity and UNKNOWN is never treated as cancelled.
## Requirements
### Requirement: An order exists only after an ALLOW decision
`Order.submit(intent, decision, submitted_at)` SHALL create an order in status `SUBMIT_PENDING` with the decision's authorised quantity, and SHALL fail if:
- the decision is a REJECT;
- the decision names another `client_order_id`;
- the decision's requested quantity differs from the intent's quantity;
- `submitted_at` is not UTC or is before `decided_at`.

#### Scenario: Submitted with partial authorisation
- **WHEN** an intent for 100 shares is submitted with an ALLOW for 60
- **THEN** the order is `SUBMIT_PENDING` with quantity 60 and filled quantity 0

#### Scenario: Direct construction cannot bypass the rules
- **WHEN** an order is built without `submit`, with a REJECT decision, with a status that contradicts its fills (for example FILLED with nothing filled), or with fills that exceed the authorised quantity or repeat an id
- **THEN** creation fails, because the order keeps its `RiskDecision` and checks these invariants on every construction

#### Scenario: Rejected or mismatched decision
- **WHEN** the decision is a REJECT, belongs to another intent or requested another quantity
- **THEN** no order is created

### Requirement: Order status transitions are explicit
An order SHALL change status only through these transitions:
- `SUBMIT_PENDING` → `ACCEPTED`, `REJECTED` or `UNKNOWN`;
- `UNKNOWN` → `ACCEPTED`, `REJECTED`, `CANCELLED` or `EXPIRED`;
- `ACCEPTED` or `PARTIALLY_FILLED` → `CANCELLED` or `EXPIRED`.

`FILLED`, `CANCELLED`, `REJECTED` and `EXPIRED` SHALL be terminal. Any other transition SHALL fail with an error naming both states. `PARTIALLY_FILLED` and `FILLED` SHALL be reachable only through fills. Each transition SHALL return a new order and leave the original unchanged.

#### Scenario: Acceptance does not fill
- **WHEN** a `SUBMIT_PENDING` order is accepted
- **THEN** its status is `ACCEPTED` and its filled quantity is still 0

#### Scenario: Unknown is not cancelled
- **WHEN** a `SUBMIT_PENDING` order becomes `UNKNOWN`
- **THEN** its status is `UNKNOWN`, it is not terminal, and it can still be accepted, rejected, cancelled or expired

#### Scenario: Illegal transition
- **WHEN** a `FILLED` order is cancelled, or a `SUBMIT_PENDING` order is set to `FILLED` directly
- **THEN** the call fails and the order is unchanged

### Requirement: Fills drive filled quantity and status
`apply_fill` SHALL accept a `Fill` only when the order is `ACCEPTED`, `PARTIALLY_FILLED` or `UNKNOWN`. The `Fill` SHALL hold a fill id, a client order id, a symbol, a side, a positive whole quantity, a positive price, a non-negative commission and a UTC `filled_at`. The fill SHALL match the order's client order id, symbol and side. Its quantity SHALL NOT exceed the remaining quantity, its `filled_at` SHALL NOT be before `submitted_at`, and its fill id SHALL NOT have been applied before. The result SHALL be `FILLED` when nothing remains, otherwise `PARTIALLY_FILLED`. The order SHALL expose its filled quantity, its remaining quantity, its exact filled notional, its total commission and its average fill price.

#### Scenario: Two partial fills complete the order
- **WHEN** an accepted order of 100 receives fills of 40 at 5.25 and 60 at 5.26
- **THEN** it is `PARTIALLY_FILLED` after the first and `FILLED` after the second, with notional 40×5.25 + 60×5.26 and average price 5.256

#### Scenario: Overfill
- **WHEN** a fill exceeds the remaining quantity
- **THEN** it fails and the order is unchanged

#### Scenario: Fill for another order or side
- **WHEN** a fill has a different client order id, symbol or side
- **THEN** it fails

#### Scenario: Duplicate fill id
- **WHEN** a fill id already applied to the order is applied again
- **THEN** it fails

#### Scenario: Fill after cancellation
- **WHEN** a fill arrives for a `CANCELLED` order
- **THEN** it fails (late fills are handled in phase 5 with reconciliation)

#### Scenario: Fill on an unknown order
- **WHEN** an `UNKNOWN` order receives a valid fill
- **THEN** it becomes `PARTIALLY_FILLED` or `FILLED`

