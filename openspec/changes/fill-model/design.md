## Context

`MarketBar` (closed bars with `open_at`, `close_at`, `available_at`, OHLC, volume), `Order` (status, remaining quantity, `submitted_at`), `Fill` (with a `commission` field and sub-penny prices allowed) and `CostEstimate` (slippage, commission, regulatory fee, locate) all exist. `backtest.yaml` already declares `signal_execution: next_observable_event`, `ambiguous_intrabar_policy: conservative_stop_first` and `require_closed_bars: true`.

## Goals / Non-Goals

**Goals:** deterministic, conservative fills on closed bars, with costs consistent with risk.

**Non-Goals:**
- Running the backtest: the clock, the event loop, applying fills to the ledger and the hybrid rule are `backtest-runner`.
- STOP_LIMIT orders, queue position, quotes or ticks.
- Premarket specifics: the MVP trades the regular session only.

## Decisions

### D1. Limits: no fill on a touch
- A resting limit fills only if the bar trades strictly through it (`low < L` for a buy, `high > L` for a sell), at the limit price. There is no price improvement and no extra slippage: it is passive.
- A limit already marketable at the open fills at the open with adverse cost, capped at the limit.

A touch without trading through is the classic source of optimistic backtests, so it gives no fill.

### D2. Stops: triggered by touch, filled with adverse cost
A stop triggers when the bar reaches it (`high ≥ S` for a buy, `low ≤ S` for a sell). It fills at the stop with adverse cost, or at the open with adverse cost when the bar opens beyond the stop (a gap). That makes stops pessimistic and limits pessimistic, which is the intent.

### D3. STOP_LIMIT refused
`OrderIntent` admits STOP_LIMIT, but nothing uses it yet. The fill model raises `FillModelError` rather than guessing (fail closed).

### D4. One bar, several orders
Evaluation order: STOP and MARKET first, then LIMIT (`conservative_stop_first`); ties keep their input order. Every fill uses up a shared participation budget, `floor(volume × pct / 100)` shares per bar and symbol. A fill can be partial, and the rest stays working for the next bar. Volume 0 means no fills.

This order does not change quantities, because the hybrid rule already guarantees that exits never exceed the position. It decides who uses the volume first, and the protective exit wins.

### D5. Fees in `Fill.commission`
`Fill` has a single cost field, so it carries the explicit costs of the fill:
- **commission:** `max(min_per_order, per_share × filled_after) − max(min_per_order, per_share × filled_before)` when the order already has fills, and `max(min_per_order, per_share × qty)` for its first fill. This spreads the minimum per order across partial fills without charging it twice.
- **plus** `regulatory_fee_per_share_sold × qty` on sells;
- **plus** `locate(price) × qty` on short entries (SELL with purpose OPEN).

The ledger already subtracts `commission` from net P&L, so net = gross − every explicit cost, while spread and slippage stay in the price (`docs/validation.md`).

*Alternative:* add a separate `fees` field to `Fill`. Rejected for now: it would touch `Fill`, `Order` and the ledger for no gain in the MVP.

### D6. Time and identity
- **No lookahead:** a bar fills an order only if `bar.open_at ≥ order.submitted_at`. An older bar raises `FillModelError`, because passing it is a runner bug.
- `filled_at = bar.close_at`.
- `fill_id = "<client_order_id>-<bar open_at UTC, YYYYMMDDTHHMM>"`, deterministic and unique per order and bar.

### D7. Inputs are checked
These raise `FillModelError`:
- an order for another symbol than the bar;
- an order that is not `ACCEPTED` or `PARTIALLY_FILLED`;
- a participation value outside (0, 100];
- a missing cost estimate.

## Risks / Trade-offs

- [Bars hide the order of prices inside the bar] → Pessimistic rules: no fill on a touch for limits, stops fill with adverse cost, stops first.
- [A participation of 10 % may be optimistic in the thinnest names] → It is a hypothesis, and reports can test 5 %.

## Migration Plan

New package. `backtest.yaml` gets a value where it had `null`.

## Open Questions

None blocking. For approval: the 10 % participation, and D5 (fees inside `commission`).
