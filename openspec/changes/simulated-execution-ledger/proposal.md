## Why

`risk-sizing-policy` decides from a `RiskSnapshot`, but nothing produces one yet. `docs/architecture.md` requires these before Paper:
- positions change only with confirmed fills;
- partial fills and cancellations are handled;
- zero crossings and accidental reversals are refused;
- reservations and P&L stay consistent.

This change adds the in-memory ledger that keeps that state. It is the last piece the phase 3 backtest needs to run an intent through risk, order and fill and back into risk.

## What Changes

- **`Position`** (domain): one per symbol, with a direction and FIFO lots (quantity, price), so realized P&L is exact in Decimal.
  - An OPEN fill adds a lot. A fill in the opposite direction is refused, because adding to or averaging a position comes only from an entry order.
  - A CLOSE fill consumes lots FIFO and returns the realized gross P&L. Closing more than the open quantity (a zero crossing) is refused.
  - It exposes quantity, average entry, cost basis and unrealized P&L at a mark.
- **`ExecutionLedger`** (single writer, in memory), built with the initial equity and the session day.
  - `record_submission(order, assessment)`: registers a `SUBMIT_PENDING` order with the `RiskAssessment` that authorised it. The decision must be the same.
  - `record_status(client_order_id, status)`: acknowledgement, unknown, cancel, expiry, reject.
  - `record_fill(fill)`: applies the fill to the order and to the position, and accrues its commission.
  - `mark(symbol, price)`: sets the conservative mark.
  - `move_stop(symbol, stop)`: sets the protective stop recorded for a position. It is needed by the hybrid rule, and the policy layer, not the ledger, decides when moving it is allowed.
  - `latch_daily_loss()`: sets the latch.
  - `start_session(day)`: begins a later session, resetting realized net P&L today and the latch.
  - Every operation is atomic: it either applies completely or raises, leaving state unchanged.
- **Reservations:**
  - A pending entry reserves `remaining quantity × per-share risk + fixed costs` from its assessment.
  - A fill shrinks the reserve, because the filled part becomes an open position counted by its worst case.
  - A terminal status (filled, cancelled, expired, rejected) releases what is left.
- **`snapshot(data_stale)`** builds the `RiskSnapshot` that risk consumes:
  - `equity` = initial equity + realized net P&L since the start of the run;
  - realized net P&L today;
  - open positions with their stop and mark;
  - pending entries with their reserves;
  - pending closes, meaning the remaining quantity of open CLOSE orders;
  - `daily_loss_latched`, and `unknown_order_state` when any order is `UNKNOWN`.
- No fill model: deciding when a simulated order fills against bars is phase 3. The ledger records the fills a simulator or a broker produces.
- No new dependency.

## Capabilities

### New Capabilities
- `position-accounting`: FIFO position, exact realized and unrealized P&L, reversal refused.
- `execution-ledger`: orders, fills, reservations, session and latch, risk snapshot.

### Modified Capabilities
- None.

## Impact

- New code: `src/trading_bot_lab/domain/position.py` and `src/trading_bot_lab/ledger/` (`ledger.py`). Tests go in `tests/unit/domain/` and `tests/unit/ledger/`.
- Deferred to phase 5: persistence, idempotent commands, late fills after a cancel, duplicate broker events, reconciliation and the audit journal. Single ownership per symbol is deferred to `hybrid-risk-manager-rule` and phase 5.
