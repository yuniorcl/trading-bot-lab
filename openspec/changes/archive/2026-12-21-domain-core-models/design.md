## Context

This is the first change of phase 2 ("Dominio puro"). The architecture states:
- the cycle Intent → RESERVED/REJECTED → SUBMIT_PENDING → ACK/UNKNOWN → PARTIALLY_FILLED → FILLED/CANCELLED/REJECTED/EXPIRED;
- "UNKNOWN no equivale a cancelada";
- position updates come only from confirmed fills;
- prices are Decimal, quantities are whole shares, and times are UTC.

The `config/risk.yaml` setting `require_stop_plan: true` means every entry needs a stop. Phase 1 already gives `MarketBar`, `SYMBOL_PATTERN` and `UsEquityCalendar`. Nothing consumes these models yet. The consumers are the next three changes of phase 2 and the phase 3 backtest runner.

## Goals / Non-Goals

**Goals:**
- Models that are valid by construction (rich, not anemic). An invalid intent, decision, order or fill cannot exist.
- An order status machine where every illegal move raises an error instead of being corrected.
- Deterministic, reproducible event order and time for simulation.

**Non-Goals:**
- Sizing, reservations, daily loss and the two-symbol limit (`risk-sizing-policy`).
- `Position`, P&L and fill accounting (`simulated-execution-ledger`).
- Late fills after cancel, duplicate broker events, persistence, idempotent commands and reconciliation (phase 5).
- Ports (`BrokerPort`, `Clock` protocol, handler registries): no consumer yet.

## Decisions

### D1. Side and purpose instead of four order sides
`side` is BUY or SELL, and `purpose` is OPEN or CLOSE. The direction follows from them:
- BUY + OPEN opens a long, and SELL + OPEN opens a short;
- SELL + CLOSE closes a long, and BUY + CLOSE closes a short.

This keeps the broker vocabulary (Alpaca uses buy/sell plus position state) and makes a reversal (closing more than held) a ledger rule rather than a type.
*Alternative:* sides BUY, SELL, SELL_SHORT and BUY_TO_COVER. These encode the same information twice and allow contradictions.

### D2. Entry intents carry the protective stop
An OPEN intent requires `stop_loss`. When the intent has an entry price (limit, or stop for a STOP order), the stop must sit below that price for a long and above it for a short. A MARKET entry has no price to compare against, so `risk-sizing-policy` checks the stop against a reference price there. CLOSE intents have no `stop_loss`.

### D3. US minimum price increment
Limit and stop prices are rejected unless they are multiples of $0.01 at $1.00 or more, or of $0.0001 below $1.00. This is the SEC Reg NMS Rule 612 tick rule, which brokers enforce, so failing closed here avoids simulating orders a broker would reject. Fill prices are not checked against it: real fills can carry sub-penny prices (the CSBR bars have prices like 5.6527).

### D4. ALLOW or REJECT, nothing in between
`RiskDecision` is either ALLOW with `1 ≤ authorised_quantity ≤ requested`, or REJECT with `authorised_quantity == 0` and at least one reason. It names the intent's `client_order_id` and the requested quantity. `Order.submit` refuses a REJECT, a decision for another intent, or one whose requested quantity differs from the intent's.

### D5. Explicit transition table
| From | To |
|---|---|
| SUBMIT_PENDING | ACCEPTED, REJECTED, UNKNOWN |
| UNKNOWN | ACCEPTED, REJECTED, CANCELLED, EXPIRED (and fills) |
| ACCEPTED | CANCELLED, EXPIRED (and fills) |
| PARTIALLY_FILLED | CANCELLED, EXPIRED (and fills) |
| FILLED, CANCELLED, REJECTED, EXPIRED | nothing (terminal) |

`PARTIALLY_FILLED` and `FILLED` are reached only through `apply_fill`, never set directly, so "no fill from an ACK" holds by construction. A fill is accepted in `ACCEPTED`, `PARTIALLY_FILLED` and `UNKNOWN`. A fill on `UNKNOWN` is evidence the order exists, which phase 5 reconciliation also relies on.

*Trade-off:* a fill after CANCELLED (the cancel/fill race) is refused in this change. That fails closed, but it is not realistic. Phase 5 adds it together with reconciliation.

### D6. Immutable orders; fills checked strictly
`Order` is a frozen dataclass that keeps its fills as a tuple, and every event returns a new `Order`. A fill must:
- match the order's `client_order_id`, symbol and side;
- have quantity ≤ remaining and a price > 0;
- have commission ≥ 0 and `filled_at` ≥ `submitted_at`;
- have a `fill_id` not already applied.

A repeated `fill_id` is an error rather than an ignored duplicate: deduplicating broker events is phase 5 work.

`filled_notional` is exact. `average_fill_price` is notional divided by quantity, which is exact whenever the division terminates. Otherwise it is rounded to the 28 digits of the Decimal context, and it is never used for accounting.

### D6b. The order keeps its decision (verify finding)
`Order` stores its `RiskDecision`, and its quantity is the authorised quantity. All invariants are checked when an order is constructed, not only in `submit`:
- the decision is an ALLOW for the same intent and the same requested quantity;
- `submitted_at` is UTC and not before the decision;
- the fills belong to the order, have unique ids and do not exceed the quantity;
- the status is consistent with the filled quantity.

`transition_to` and `apply_fill` go through `dataclasses.replace`, so every event is checked again.

### D7. Clock and queue in `engine/`
`VirtualClock(start)` exposes `now()` and `advance_to(t)`. It refuses a non-UTC time and any move backwards, while moving to the same instant is a no-op.

`EventQueue[T]` takes the clock. `schedule(at, payload)` refuses `at < clock.now()`. `pop()` returns the earliest event and advances the clock to it. Ties keep insertion order, so the result is deterministic and needs no seed.

*Trade-off:* same-instant events are delivered FIFO with no priority by kind (for example a bar before a fill). The phase 3 runner sets that priority by the order in which it schedules events. That decision belongs to the backtest's fill model, not here.

### D8. Identifiers
A `client_order_id` is 1–64 characters from `[A-Za-z0-9._-]`. That fits within Alpaca's limit, which our reading of its documentation puts at 128 characters (not checked again for this change). How ids are generated is decided in phase 3, where the run makes them deterministic.

### D9. Origin: who asked for the intent (added after the drift review)
`docs/requirements.md` NFR03 asks for the trace signal → risk → intent → order → fill, and the architecture's `OrderIntent` names `strategy_version`. Each intent therefore carries an `Origin`: either STRATEGY (id, version and, for entries, the `signal_id`) or MANUAL. `Signal` gains a `signal_id`.
*Trade-off:* exits from a strategy may have no signal, because a protective rule such as a stop or target in `hybrid-risk-manager-rule` is not a new trading idea. A hybrid entry is MANUAL and its managed exits are STRATEGY, so ownership is visible in each intent. Who may act on a symbol (single owner) is enforced later, by the ledger and in phase 5.

## Risks / Trade-offs

- [Models chosen before their consumers] → Kept to what the four phase 2 changes need, and changes can still modify them. No ports.
- [Tick rule too strict for an exotic case] → The rule is public and simple, and rejecting fails closed. If a strategy needs something else, an ADR decides it.
- [Refused late fill hides a real race] → Documented here and in the spec, and phase 5 must add it before Paper.

## Migration Plan

New modules only. Nothing to migrate.

## Open Questions

None blocking. The same-instant event priority (D7) is decided in phase 3.
