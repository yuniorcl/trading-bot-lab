## Why

Phase 2 builds the deterministic core with no IO. `docs/architecture.md` requires separating signal, intent, risk authorisation, execution and fill, and says that no fill is ever inferred from an ACK. Today the lab has bars and a universe, but nothing that can express "a strategy wants X", "risk allows N shares" or "an order received a fill". Without a virtual clock and a deterministic event order, a backtest can't be reproduced. The next changes need these models first: risk sizing, the simulated ledger and the hybrid risk manager.

## What Changes

- **Trading intents** (`domain/trading.py`):
  - `Signal`: strategy id and version, symbol, LONG or SHORT, `decision_at`, the `data_as_of` the decision was based on (it must not be after `decision_at`), and evidence as key/value text.
  - `OrderIntent`: client order id, symbol, side, purpose (OPEN or CLOSE), whole-share quantity, order type (MARKET, LIMIT, STOP or STOP_LIMIT) with exactly the prices that type needs, and TIF `DAY`.
    - Prices follow the US minimum increment: $0.01 at $1.00 or more, $0.0001 below.
    - An OPEN intent carries a protective stop on the correct side of its entry price.
  - `Origin` on every intent: STRATEGY (id, version and, for entries, the `signal_id` of the `Signal`) or MANUAL. This gives the signal → intent → order trace (NFR03).
  - `RiskDecision`: either ALLOW with an authorised quantity between 1 and the requested quantity, or REJECT with at least one reason and quantity 0.
- **Order lifecycle** (`domain/orders.py`):
  - An `Order` exists only from an intent plus an ALLOW decision for that same intent, starting at `SUBMIT_PENDING` with the authorised quantity.
  - Allowed status transitions are explicit. `UNKNOWN` is a real state, not a cancellation. Terminal states accept nothing more.
  - `Fill` values change the filled quantity and the status. Only fills do: an ACK never fills.
  - A fill must match the order, must not exceed the remaining quantity, and its id must be new.
  - Orders are immutable: each event returns a new `Order`.
- **Virtual clock and event queue** (`engine/clock.py`, `engine/events.py`):
  - A UTC clock that only moves forward.
  - A queue that delivers events by time, with ties in insertion order, and advances the clock to each event.
  - An event scheduled before the clock's current time is refused.
- No new dependency. No config change. No IO.

## Capabilities

### New Capabilities
- `trading-intents`: signal, order intent and risk decision contracts.
- `order-lifecycle`: order status machine and fills.
- `virtual-clock`: monotonic simulated time and deterministic event ordering.

### Modified Capabilities
- None.

## Impact

- New code in `src/trading_bot_lab/domain/` and a new `src/trading_bot_lab/engine/` package. Tests go in `tests/unit/domain/` and `tests/unit/engine/`.
- The following are deliberately left to later changes, each with its own consumer:
  - `Position` and fill accounting go to `simulated-execution-ledger`.
  - Sizing and reservations go to `risk-sizing-policy`.
  - Late fills after a cancel, duplicate events and reconciliation of `UNKNOWN` go to phase 5.
