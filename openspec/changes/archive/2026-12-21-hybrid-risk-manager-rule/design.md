## Context

- `docs/trading-rules.md` (Risk Manager Hybrid P0) asks for:
  - a per-symbol plan with an absolute stop, targets in R, a maximum quantity, a time exit and ownership conditions;
  - quantities and risk recomputed after a partial fill;
  - exits that never exceed the remaining position;
  - an explicit simulated mechanism when OCO or stop orders are missing;
  - the research example "parcial 50% a 1R y restante a 2R", with optional breakeven only after the partial fills;
  - no assumption that fills happen at the same time;
  - a handoff to the human.
- `docs/architecture.md` adds: the bot cannot stop external actions; it detects them and suspends its management if they diverge.
- Existing pieces: `Position` and `ExecutionLedger` know the position and the fills, `OrderIntent` with `Purpose.CLOSE`, and `require_order_price` for the tick rule.

## Goals / Non-Goals

**Goals:** a pure, deterministic and replayable rule that says, at every step, which exit orders should be working, with oversell impossible by construction.

**Non-Goals:**
- Comparing the desired orders with the working ones, creating client order ids or sending anything: that is the phase 3 runner, plus phases 5 and 7.
- Persisting the plan or its progress: phase 5.
- Any broker: ADR-011 (independence; the broker is chosen after validation).
- Configuring plans in YAML: the plan is built in code or by the user.
- Breakeven net of costs: it waits for the phase 3 cost model.
- Adding to a position or trailing stops: out of the MVP.

## Decisions

### D1. Desired state, not commands
The rule returns the exit orders that **should** be working, not "send", "cancel" or "replace" commands.

Repeating the same step gives the same answer (idempotent). It does not need to know which orders reached the broker, and a single pure function can be tested without mocks.

*Alternative:* incremental commands. Rejected: they depend on what was already sent, which is exactly what reconciliation (phase 5) has to resolve.

### D2. No oversell, by construction
On every step:

`stop.quantity + Σ exit.quantity ≤ observed position quantity`

A stop on the whole position plus a resting target limit could both fill, and with no OCO that oversells. That is why targets are not resting orders: the rule triggers them (D3). Every desired order has a quantity of at least 1; an order of 0 is omitted.

### D3. Triggered targets (simulated OCO)
- Target `i` has the price `entry ± kᵢ·R` (+ for a long, − for a short).
- Its price is rounded to the tick **toward the entry**, so it never promises more than `kᵢ·R`.
- When the mark reaches the price of the next untriggered target, that target becomes triggered.
- From then on the stop covers the remaining quantity minus the triggered and unfilled targets, and the rule requests a marketable LIMIT exit at the target price.
- **Breach protection:** if a triggered target is still unfilled and the mark comes back through the current stop, the rule replaces the unfilled rest with a MARKET exit tagged `STOP_BREACH`. Its fill is not guaranteed, as with any stop.

*Alternative:* resting stop and resting targets, relying on the broker's OCO. Rejected for now: support is unknown and the backtest needs to be able to simulate it.

### D4. Quantities and R
- `R = |average entry − plan stop|` per share. Targets trigger only **after the entry order has ended** (filled, cancelled or expired).
- While the entry is still working, only the stop protects the filled quantity. R is computed on the final average entry, so the targets do not move halfway through.
- Target quantities: `qᵢ = floor(entry_filled × fractionᵢ)`. If the fractions add up to 100 %, the last target takes the rest, so nothing is lost to rounding. If they add up to less, the rest is managed by the stop and the time exit.
- A target whose quantity rounds to 0 is skipped.

### D5. The stop only protects more
`progress.stop` starts at the plan stop and only moves toward protection: up for a long, down for a short.

Breakeven `ENTRY_PRICE` applies once target 1 has filled completely. The stop becomes the average entry, rounded to the tick on the protective side (up for a long, down for a short), but only if that is more protective. Breakeven net of costs is deferred (phase 3).

### D6. Time exit
When `now ≥ exit_by`, the rule wants a single MARKET exit tagged `TIME` for the whole observed quantity, and no stop and no targets. The quantity counts only once, so D2 still holds. The status becomes `EXITING` until the position is flat.

### D7. Suspension: the bot steps aside but does not leave the position unprotected
The rule suspends with a reason when:
- the observed quantity differs from `entry_filled − Σ exit fills`;
- the observed direction differs from the plan;
- `entry_filled` exceeds `max_quantity`;
- R ≤ 0, meaning the stop is not on the protective side of the entry.

While `SUSPENDED`:
- it drops the targets and the time exit;
- it keeps **only** the protective stop at the current price, capped at the observed quantity, and none if the direction does not match;
- it raises nothing.

Leaving the suspension requires a handoff or a new plan. That keeps protection where it is viable (`docs/trading-rules.md`) without the bot fighting an external change.

### D8. States
`ARMED` (no fill yet) → `ACTIVE` → `EXITING` (time) → `DONE` (flat after fills).

From any state other than `DONE`, two other moves are possible:
- `SUSPENDED`, by the rule;
- `HANDED_OFF`, by `handoff(progress)`.

`HANDED_OFF` and `DONE` are terminal and want no orders. `ARMED` with no fill wants no orders.

### D9. Origin of the exits
The exits are recorded as a STRATEGY origin with `strategy_id = "hybrid-exit"` and the plan's version once the runner turns them into `OrderIntent`s. `OriginKind` does not change.

## Risks / Trade-offs

- [A triggered target that does not fill and then falls back leaves its quantity without a resting stop until the breach is detected] → D3 converts it to MARKET at the breach. The gap is one observation, which the backtest measures.
- [Targets do not trigger while the entry is still filling] → Conservative. The step records the reason so the user can see it.
- [Suspension keeps a stop that the user may not want] → It is capped at the observed quantity and is removed with a handoff.

## Migration Plan

New module only. ADR-011 goes in as PROPUESTO documentation.

## Open Questions

None blocking. For approval: D1 (desired state), D3 (triggered targets with breach protection), D4 (targets only after the entry ends), D7 (suspension that keeps the capped stop).
