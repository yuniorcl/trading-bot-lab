## Context

This is phase 2, the second change. The inputs it builds on already exist:
- `OrderIntent` (side, purpose, entry price, stop loss, origin) and `RiskDecision` (ALLOW/REJECT with reasons), from `domain-core-models`;
- `RiskConfig` (`config/risk.yaml`): equity 3000, 15 per trade, 35 per day, 2 symbols, price ≤ 8, exposure ≤ 1× equity, the add, average-down and reversal flags all false, and every `block_on_*` flag true;
- `CostAssumptions` (`config/backtest.yaml`), where every value is `null`.

`docs/trading-rules.md` gives the sizing formula and the invariants, and leaves the exact daily loss formula to the user. Nothing yet produces account state: the ledger is the next change.

## Goals / Non-Goals

**Goals:**
- One pure function that sizes or rejects an intent and explains every number.
- An exact, approved daily loss formula with no double counting.
- Fail closed whenever an input is unknown.

**Non-Goals:**
- Building the snapshot from fills: that is `simulated-execution-ledger`.
- Persisting the latch across restarts, the E-stop and reconciliation: phase 5.
- Session-time gates (regular session only, last N minutes, halts): the phase 3 runner, which has the calendar and the bars.
- Choosing cost values: phase 3 (cost model) with user approval. Adding to positions, averaging down and reversals: disabled in the MVP.

## Decisions

### D1. Inputs are explicit values, not services
`evaluate(intent, snapshot, costs, reference_price, short_availability)` takes everything it uses as arguments. It needs no clock, store or broker. That makes every decision reproducible from its inputs, which the backtest manifest will record.

`RiskSnapshot` is risk's own read model:
- `equity`, `session_day` and `realized_net_today`;
- open positions: symbol, direction, quantity, `average_entry`, `stop` and a conservative `mark`;
- pending entries: symbol, direction, quantity, `entry_price` and `reserved_risk`;
- pending closes: symbol and quantity;
- the flags `daily_loss_latched`, `unknown_order_state` and `data_stale`.

The snapshot validates itself: Decimal amounts, positive quantities and one row per symbol. The stop is deliberately not checked against the average entry: a stop moved to breakeven or beyond (allowed after a partial exit by `docs/trading-rules.md`) commits no loss, and the `max(0, …)` in D4 already handles it. Defining it now, ahead of the ledger, is deliberate: risk is its consumer, and tests can build it directly.
*Alternative:* depend on the ledger's `Position`. That would make this change wait for the next one.

### D2. `RiskLimits` from `RiskConfig`, refusing unsupported switches
`RiskLimits.from_config(RiskConfig)` copies the limits into a dataclass. If `allow_average_down`, `allow_add_to_position` or `allow_reversal` is true, or `require_stop_plan`, `reserve_pending_entry_risk` or any `block_on_*` is false, it raises an error. The MVP does not implement those modes, so a config that turns them on must fail instead of being silently ignored.

### D3. Sizing formula (from `docs/trading-rules.md`)
For an OPEN intent:
- **Entry price** `E` = the intent's limit price, else its stop price, else `reference_price` (MARKET). A MARKET entry without a positive reference price is rejected, and so is one whose stop is on the wrong side of the reference price.
- **Per-share risk** `r = |E − stop| + slippage(E) + slippage(stop) + 2 × commission_per_share + fees`, where:
  - `slippage(p) = p × adverse_slippage_bps / 10000`;
  - `fees` = the per-share regulatory fee estimate (one leg of the round trip is a sell), plus `locate_cost_per_share` for a short.
- **Fixed costs** `F = 2 × min_commission_per_order`. This overestimates commission, because the real charge is `max(min, per_share × qty)` per order and never more than `min + per_share × qty`. Being conservative is intended.
- **Budget** `B = min(max_risk_per_trade, daily headroom)` (D4).
- **Size by risk** `q_risk = floor((B − F) / r)`, which is 0 when `B ≤ F`.
- **Size by exposure** `q_exp = floor((equity × max_gross_exposure_equity_multiple − gross exposure) / E)`, where gross exposure is `Σ open qty × mark + Σ pending qty × entry_price`, for longs and shorts alike.
- **Size by position** `q_pos = floor(equity × max_position_equity_fraction / E)`: one position may not exceed 25 % of equity (user decision, 2026-12-21).
- **Authorised** `q = min(requested, q_risk, q_exp, q_pos)`. The decision is ALLOW if `q ≥ 1`, otherwise REJECT naming the cap that bound.
- **Reserved risk** = `q × r + F`. It is returned in the assessment so the ledger can add it to the snapshot's pending entries.

Worked example. Assumed costs, not approved values: commission 0.005/share, minimum 1.00/order, slippage 10 bps, regulatory fee 0.0002/share. Take a LONG LIMIT entry at 5.25 with a stop at 5.00, a fresh day and equity 3000.
- `r = 0.25 + 0.00525 + 0.005 + 0.01 + 0.0002 = 0.27045` and `F = 2.00`.
- `q_risk = floor(13.00 / 0.27045) = 48` and `q_exp = floor(3000 / 5.25) = 571`.
- `q_pos = floor(750 / 5.25) = 142`.
- That gives 48 shares with a reserved risk of 14.9816.

### D4. Daily loss: two numbers, no double counting (needs user approval)
- **Day loss** (what was really lost, which drives the latch):
  `day_loss = −realized_net_today + Σ_open max(0, adverse(mark) × qty + exit_costs)`, where:
  - `adverse(mark)` is `average_entry − mark` for a long and `mark − average_entry` for a short;
  - the exit costs are slippage at the mark, one commission (at least the minimum) and the sell fee if the exit is a sell. If costs are unknown, the exit costs are 0 in this number and the entry gate rejects anyway.
  - When `day_loss ≥ daily_loss_limit`, the policy reports `should_latch`. Persisting the latch is the ledger's job, and it lasts until the next session.
- **Committed loss** (what could be lost if every stop is hit, which drives headroom):
  `committed = −realized_net_today + Σ_open max(0, worst(qty) + exit_costs) + Σ_pending reserved_risk`, where:
  - `worst` = `average_entry − min(stop, mark)` for a long and `max(stop, mark) − average_entry` for a short;
  - if price already gapped through the stop, the mark is used.
  - **Headroom** = `daily_loss_limit − committed`.
- **Why no double counting:** an open position's unrealized loss is a part of its worst case, never added to it. A pending entry's reserve is released by the ledger when it fills (it becomes an open position) or ends. A realized gain increases the headroom.
- *Alternative:* one number, `realized + unrealized + reserves`, as the trading rules sketch it. Then merely placing a pending order could latch the whole day. Keeping reserves out of the latch while counting them in the headroom gives the same protection without false latches.

### D5. Gates collect every reason
An OPEN intent is rejected when any gate fails, and the decision lists all the failures, so the audit shows every reason at once. The gates are:
- `daily_loss_latched`, or `day_loss ≥ limit`;
- `unknown_order_state` or `data_stale`;
- unknown costs;
- `E > max_symbol_price`;
- a missing or invalid reference price for MARKET, or a stop on the wrong side;
- a symbol already held or with a pending entry (no adding, no averaging down, no reversal);
- the number of distinct symbols among open and pending reaching `max_concurrent_symbols`;
- for a short, availability that is not AVAILABLE, or an unknown locate cost.

### D6. CLOSE intents reduce only
A CLOSE intent is allowed even while blocked (latched, unknown state or stale data), because reducing risk must stay possible (`allow_protective_reductions_when_blocked`). It requires an open position in the intent's direction and `requested ≤ open quantity − pending close quantity`. It reserves no risk and needs no costs. A larger request is rejected as a reversal, not trimmed: an exit that is too big is a bug in its caller.

### D7. Short availability is an explicit input
`ShortAvailability` is AVAILABLE, UNAVAILABLE or UNKNOWN. The lab has no locate source (`short.availability_source: null`), so callers pass UNKNOWN and shorts are rejected. A phase 3 exploratory scenario may pass AVAILABLE explicitly, and its report must say so.

### D8. Exact arithmetic
Every amount is Decimal. Quantities use floor division of Decimals, which needs no rounding mode, and the breakdown keeps exact values. No float appears anywhere.

## Risks / Trade-offs

- [Every entry is rejected until costs are approved] → This is the configured fail-closed behaviour. Tests use explicit `CostEstimate` values, labelled as assumptions.
- [The commission overestimate shrinks size slightly] → Accepted: it errs on the safe side. Phase 3 can refine it with an approved cost model.
- [The snapshot is defined before the ledger] → It is risk's own view, and the ledger adapts to it.
- [The regulatory fee as a per-share estimate is crude (the SEC fee is charged on sold notional)] → It is an input, and phase 3 decides the model.

## Migration Plan

New package only.

## Open Questions

None. The user approved D4 and the 25 % per-position cap on 2026-12-21, and kept the fixed 15 USD per trade instead of a percentage of equity. Testing SPY/AAPL and an earlier walk-forward go to ADRs when phase 3 opens.
