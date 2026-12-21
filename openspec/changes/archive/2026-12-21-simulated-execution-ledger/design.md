## Context

Phase 2, third change. The pieces that exist:
- `Order` (immutable, with its `RiskDecision`; only fills fill it) and `Fill`;
- `RiskPolicy.evaluate` → `RiskAssessment` (decision, `reserved_risk`, `SizingBreakdown` with `per_share_risk` and `fixed_costs`, `should_latch`);
- `RiskSnapshot`, risk's read model, whose shape this change fills.

`docs/architecture.md` says the position updates only with confirmed fills or an audited reconciliation, and that cross-zero fills are prepared for and accidental reversals refused. `docs/trading-rules.md` says to reserve the risk of pending orders, consider partial fills, latch the daily loss until the next session and never reset it by restarting or recovering.

## Goals / Non-Goals

**Goals:**
- Exact, auditable accounting of positions and realized P&L from fills.
- A `RiskSnapshot` that always matches the orders and fills recorded.
- Reservations that follow partial fills and are released at the end of an order.

**Non-Goals:**
- A fill model (when a limit or stop fills on a bar, slippage, participation): phase 3.
- Persistence, restart, idempotency, late fills after a cancel, duplicate broker events, reconciliation and the audit journal: phase 5.
- Ownership rules between manual and strategy, and position adoption: `hybrid-risk-manager-rule` and phase 5.
- Trade-level reports (MAE/MFE, R multiples): phase 3 metrics.

## Decisions

### D1. FIFO lots instead of a running average
A position keeps its entry fills as lots, each a (quantity, price) pair. A close consumes the oldest lots first, so realized P&L is a sum of exact Decimal products. A running average would need a division at every close and would accumulate rounding.

The MVP allows no adding to a position, so the lots come from the partial fills of one entry order. FIFO and average cost then give the same realized P&L once the position is fully closed; FIFO is exact along the way.

`average_entry = cost_basis / quantity` exists only for display and for the snapshot (Decimal context, 28 digits). It is never used to compute P&L.

### D2. Direction from the order, reversal refused
The fill's order supplies the purpose and direction (`OrderIntent.direction`):
- an OPEN fill requires no position or one in the same direction;
- a CLOSE fill requires a position in the same direction and at most its quantity.

A fill that would cross zero is refused, and the ledger is left unchanged. That cannot happen if risk and the order bounds hold, so a refusal reveals a bug.

### D3. Realized P&L and costs
- Gross realized P&L comes from the closes: for a long, `Σ (exit − lot price) × qty`; for a short, `Σ (lot price − exit) × qty`.
- Every fill's commission is accrued when the fill is recorded (entry and exit alike), so realized net = gross realized − commissions.
- Locate and regulatory fees are not charged here, because the cost model is phase 3. The snapshot states the net as recorded.
- `realized_net_today` counts only the current session. `realized_net_total` covers the whole run and feeds `equity`.

### D4. Equity excludes unrealized P&L
`equity = initial_equity + realized_net_total`. Unrealized gains are not counted, so the exposure and position caps never grow on paper profits. Unrealized losses already enter risk through the day loss and the committed loss, so leaving them out of equity does not double count them.
*Alternative:* mark-to-market equity. Rejected: it would let an open winner enlarge the next position.

### D5. Reservations follow the order
At submission the ledger stores the assessment's `per_share_risk` and `fixed_costs`. While an OPEN order is not terminal, its reserve is `remaining quantity × per_share_risk + fixed_costs`; a fully submitted order starts at the assessment's `reserved_risk`. Partial fills reduce it, and the filled part is counted as an open position through its worst case. The fixed costs stay reserved until the order ends, which is conservative. A terminal status releases everything left. A CLOSE order reserves nothing, and its remaining quantity is reported as a pending close.

### D6. Stops and marks per position
- The first OPEN fill sets the position's stop to the entry intent's `stop_loss` and its mark to the fill price.
- `mark(symbol, price)` updates the mark. The conservative price (bid for a long, ask for a short, or the bar's adverse extreme) is chosen by the caller, the runner or replay.
- `move_stop(symbol, stop)` records a new stop. The ledger only checks that the price is positive, because the rules on when a stop may move belong to the hybrid rule.

### D7. Session and latch
- `start_session(day)` requires a later day than the current one. It resets `realized_net_today` and clears the latch.
- `latch_daily_loss()` sets the latch for the current session. The runner calls it when an assessment reports `should_latch`.
- Restarting cannot clear the latch, because nothing persists yet. Phase 5 must persist it before Paper.

### D8. Atomic operations
Each method computes the new order, the new position and the new totals, then assigns them together. Any error raises before anything is assigned, so a failed call leaves the ledger exactly as it was. Tests check this after every refused operation.

### D9. Recording requires a consistent assessment
`record_submission` refuses:
- an order that is not `SUBMIT_PENDING`;
- a `client_order_id` already recorded;
- an assessment whose decision differs from the order's;
- an OPEN order without a sizing breakdown;
- an OPEN entry for a symbol that already has a position or pending entry;
- a CLOSE order for which no matching position exists.

This keeps the snapshot valid (one row per symbol) by construction.

### D10. A partially filled entry is both a position and a pending entry (adjusts `risk-sizing-policy`)
After a partial fill, the filled part is an open position and the rest is still a pending entry, in the same symbol. The `RiskSnapshot` from `risk-sizing-policy` required one row per symbol across both collections. That rule was not in any spec, only in that change's design D1, its code and one test. The rule now reads:
- one row per symbol within open positions, and one within pending entries;
- the same symbol may appear in both only with the same direction;
- opposite directions are still refused.

The policy gate is unchanged: a symbol in use accepts no new entry. Committed loss and exposure count the position (worst case) and the pending rest (reserve) once each.

## Risks / Trade-offs

- [The ledger is not persisted] → Accepted for backtest and replay. Phase 5 adds persistence and recovery before Paper.
- [Keeping fixed costs reserved until the order ends slightly understates headroom] → Conservative by design.
- [Fees beyond commission are not charged] → They wait for the phase 3 cost model. The report says that net means net of commissions only.

## Migration Plan

New modules only.

## Open Questions

None blocking. D4 (equity without unrealized P&L) and D5 (reservations) are proposed for approval together with this change.
