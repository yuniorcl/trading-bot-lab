## Context

- `CostEstimate` (risk) already has commission per share, minimum per order, adverse slippage in bps, regulatory fee per share sold and an optional locate cost per share.
- `CostAssumptions` (config) has the same amounts plus `regulatory_fees_model` (a name, not an amount), `spread_estimate_bps` and `max_volume_participation_pct`.
- `docs/validation.md` says spread and slippage go into fill prices and are not subtracted again from net P&L. Risk still has to include them when it sizes a position.

## Goals / Non-Goals

**Goals:** approved hypothesis costs, a single conversion to `CostEstimate`, unknown costs still rejected.

**Non-Goals:**
- The fill model (when and at what price an order fills, participation): `fill-model`.
- Broker-specific fees: a later ADR (ADR-011).
- Costs that depend on time or on the symbol.

## Decisions

### D1. Regulatory fee as one amount per share sold
The SEC fee depends on notional and the FINRA TAF on shares, and both change over time. A single amount per share sold of 0.0003 covers both for prices under $8, with margin. *Alternative:* model each fee separately. Rejected for now: it adds rules without changing decisions at this size.

### D2. Spread folded into risk's adverse slippage
For risk, each crossing costs half the spread plus slippage:

`effective adverse bps = spread_estimate_bps / 2 + adverse_slippage_bps`

The `fill-model` will apply the same amounts to the fill price, so risk and fills agree, and net P&L does not count them twice.

### D3. `basis` is required
`basis: hypothesis | broker_schedule` is required. Every report can then say whether the costs are validated. While the basis is `hypothesis`, no result may be presented as certified.

### D4. Unknown costs fail closed
`cost_estimate` returns `None` if commission, minimum, regulatory fee, spread or slippage is `null`. Risk already rejects with "costs are unknown". A `null` locate cost keeps shorts blocked without stopping longs.

### D5. Locate as a percentage of the price (user, 2026-12-22)
The user sets the locate at 1 % of the share price, for testing only. `CostEstimate.locate_cost_bps` replaces `locate_cost_per_share`, and `locate(price) = price × bps / 10000`. Risk adds it once per short share at the entry price.

### D6. Assumed short availability makes the run exploratory
`short.assume_unlimited_locates: true` means every short has a locate. That is a hypothesis approved by the user, and `docs/trading-rules.md` allows it only as an explicit scenario with no certified executability. The config therefore requires `exploratory_scenarios_enabled: true` whenever locates are assumed. `short_availability(short)` returns `AVAILABLE` under that assumption and `UNKNOWN` otherwise, which is what `RiskPolicy` expects.

## Risks / Trade-offs

- [Real locates are scarce in small caps, and their cost varies from day to day] → The results are exploratory. A broker's locate data, or a per-symbol list, will replace the assumption.

- [The hypothesis values may underestimate real costs] → They are labelled `hypothesis` and are replaced by the chosen broker's schedule. The values lean conservative: 40 bps of spread and a $1 minimum per order.

## Migration Plan

Rename the config field. Nothing else reads `regulatory_fees_model`.

## Open Questions

None blocking. The values in the proposal need the user's approval.
