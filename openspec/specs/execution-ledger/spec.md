# execution-ledger Specification

## Purpose
The in-memory, single-writer execution ledger. It records orders with the risk assessment that authorised them, their status and fills, and positions, reservations, realized P&L, session and daily-loss latch. It builds the RiskSnapshot the risk policy consumes, and every operation is atomic.
## Requirements
### Requirement: Orders are recorded with the assessment that authorised them
`ExecutionLedger.record_submission(order, assessment)` SHALL record a `SUBMIT_PENDING` order. It SHALL refuse:
- an order in any other status;
- a repeated `client_order_id`;
- an assessment whose decision differs from the order's;
- an OPEN order whose assessment has no sizing;
- an OPEN order for a symbol that already has a position or pending entry;
- a CLOSE order with no position in its direction.

`record_status` SHALL apply an order status transition. A refused operation SHALL leave the ledger unchanged.

#### Scenario: Entry recorded with its reserve
- **WHEN** an OPEN order for 48 with per-share risk 0.27045 and fixed costs 2.00 is recorded
- **THEN** the snapshot shows a pending entry with reserved risk 14.98160

#### Scenario: Unknown order blocks entries
- **WHEN** a recorded order becomes `UNKNOWN`
- **THEN** the snapshot has `unknown_order_state` true until the order leaves `UNKNOWN`

#### Scenario: Duplicate or inconsistent submission
- **WHEN** a client order id is recorded twice, or the assessment belongs to another decision
- **THEN** it is refused and the ledger is unchanged

### Requirement: Fills update order, position and P&L together
`record_fill` SHALL apply the fill to its order and to the symbol's position at once:
- an OPEN fill adds a lot, and the first one sets the stop from the intent's `stop_loss` and the mark at the fill price;
- a CLOSE fill reduces the position FIFO and adds the realized gross P&L.

Every fill's commission SHALL be subtracted from realized net today and in total. A fill for an unknown order, or one that the order or the position refuses, SHALL leave the ledger unchanged.

#### Scenario: Round trip
- **WHEN** a long entry fills 48 at 5.25 (commission 1.00) and a close fills 48 at 5.50 (commission 1.00)
- **THEN** the position is flat, realized net today is 10.00 and equity is initial equity + 10.00

#### Scenario: Partial entry then cancel
- **WHEN** an entry for 48 fills 20 and is then cancelled
- **THEN** the position holds 20, and the pending entry and its reserve are gone

#### Scenario: Fill that would reverse
- **WHEN** a close fill exceeds the position
- **THEN** it is refused before reaching any state

### Requirement: Reservations follow partial fills and end with the order
While an OPEN order is not terminal, its reserve SHALL be `remaining quantity × per_share_risk + fixed_costs`. A terminal status SHALL release it. A CLOSE order SHALL reserve nothing, and its remaining quantity SHALL appear as a pending close.

#### Scenario: Partial fill shrinks the reserve
- **WHEN** the entry for 48 (0.27045 per share, fixed 2.00) fills 20
- **THEN** its reserve is 28 × 0.27045 + 2.00 = 9.5726 and a position of 20 is open

#### Scenario: Pending close
- **WHEN** a CLOSE order for 30 is recorded against a position of 48
- **THEN** the snapshot shows a pending close of 30 until the order fills or ends

### Requirement: Snapshot feeds the risk policy
`snapshot(data_stale)` SHALL build a valid `RiskSnapshot` with these values:
- `equity` = initial equity + realized net since the start of the run (no unrealized P&L);
- the session day and realized net today;
- each open position with its average entry, stop and mark;
- the pending entries with their reserves;
- the pending closes;
- the latch;
- `unknown_order_state` when any order is `UNKNOWN`;
- the given `data_stale` flag.

#### Scenario: Unrealized gains do not raise equity
- **WHEN** an open long shows an unrealized gain at its mark
- **THEN** the snapshot equity still equals initial equity + realized net

### Requirement: Marks, stops, session and latch
`mark(symbol, price)` and `move_stop(symbol, price)` SHALL update an open position with a positive Decimal price, and SHALL refuse a symbol without a position. `latch_daily_loss()` SHALL set the latch for the current session. `start_session(day)` SHALL require a later day, reset realized net today and clear the latch, and SHALL keep the run's realized net total.

#### Scenario: Latch lasts until the next session
- **WHEN** the latch is set and `start_session` is called with the next trading day
- **THEN** the latch is cleared and realized net today is 0, while equity keeps the previous realized result

#### Scenario: Same or earlier day
- **WHEN** `start_session` is called with the current day or an earlier one
- **THEN** it is refused and the latch stays

