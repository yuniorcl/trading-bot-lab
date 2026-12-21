## Context

These pieces exist:
- `MarketBar` (closed, with `available_at`) and `UsEquityCalendar` (regular hours);
- `VirtualClock`;
- `Signal`, `OrderIntent` and `Origin.from_signal`;
- `RiskPolicy.evaluate` and `should_latch`;
- `Order` and `ExecutionLedger` (orders, fills, marks, latch, sessions, snapshot);
- the hybrid `step` and `ExitPlan`;
- `fill_orders` and `cost_estimate`.

`backtest.yaml` declares `signal_execution: next_observable_event`, `ambiguous_intrabar_policy: conservative_stop_first` and `require_closed_bars: true`.

## Goals / Non-Goals

**Goals:** one loop, deterministic and without lookahead, that reuses the domain exactly as the live engine will, and leaves a complete trace.

**Non-Goals:**
- Metrics, reports and the run manifest (`backtest-metrics-report`).
- A real strategy (`first-strategy-hypothesis`).
- Premarket.
- Persistence or a CLI.
- Data staleness: a missing bar simply produces nothing.

## Decisions

### D1. Fixed order of work per bar
For each bar: clock → session change → fills → marks and latch → exits → entries.

Fills come first because they happened during the bar. The strategy comes last because it decides on the closed bar, and anything it sends can only fill from the next bar (`next_observable_event`). Bars of different symbols with the same `available_at` are processed in symbol order.

### D2. Two marks, both conservative
- **For risk** (ledger mark, daily loss): the bar's adverse extreme, low for a long and high for a short.
- **For the exit rule:** the close. Targets need the close beyond them, which is conservative for profits.

The intrabar breach case is already covered by the resting stop order, which the fill model fills on the touch.

### D3. Attached protective stop
When an entry fills on a bar, the runner immediately submits the plan's STOP for the filled quantity. Its `submitted_at` is the bar's `open_at`, as the child of a bracket order, and it is evaluated on the same bar.

If the bar also reached the stop, the position is assumed stopped in that bar (`conservative_stop_first`). Without this, a backtest would ignore stops hit in the same bar as the entry, which is optimistic.

### D4. Reconciling exits
The hybrid rule says which exits should be working. For each plan, the runner compares that with its working exit orders, keyed by tag:
- an order that is identical (same type, quantity and price) is kept;
- an order that differs is cancelled and replaced;
- an order that is missing is submitted;
- an order that is no longer desired is cancelled.

Cancellations are recorded before submissions, so the ledger never sees more pending closes than the position. Exit intents use a STRATEGY origin with `strategy_id = "hybrid-exit"` and the plan's version, and they go through `RiskPolicy` like any CLOSE.

### D5. Sessions
- The session day is the New York date of the bar's `open_at`.
- On a new day, every working order expires (DAY time in force), the ledger starts a session (the latch clears) and the plans of positions still open are suspended.
- In practice the hybrid rule's time exit closes positions before that. If one is left open, it is reported and it is not managed blindly.
- Bars outside the regular session are skipped and counted.

### D6. Latch
After the marks, `should_latch(snapshot)` is checked. On reaching the limit, the ledger latches and no further entries pass risk that session. Protective exits keep working. An assessment with `should_latch` also latches.

### D7. Runner owns identity and time
- Client order ids are `<run_id>-<5-digit sequence>`; signal ids are `<run_id>-s<sequence>`.
- `decided_at` and `submitted_at` come from the virtual clock.
- `history` passes only that symbol's bars with `available_at ≤ now`.
- A proposal whose `exit_by` is not after the current time is rejected with a reason.

### D8. Deterministic and pure in effect
No randomness, no wall-clock time and no IO. A test runs the same scenario twice and compares the results.

## Risks / Trade-offs

- [Bars hide the order of prices inside a bar] → D2 and D3 lean pessimistic.
- [Every proposal goes through risk at the close price for MARKET orders] → The reference price is the close, which is known. The fill model applies the adverse cost at the next open.

## Migration Plan

New modules only.

## Open Questions

None blocking. For approval: D2 (two marks), D3 (attached stop on the same bar) and D5 (DAY expiry and suspended plans on a new day).
