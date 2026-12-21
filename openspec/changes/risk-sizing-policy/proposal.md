## Why

`domain-core-models` can express an intent and a `RiskDecision`, but nothing decides yet. `docs/trading-rules.md` sets the risk invariants:
- size from the remaining budget and the stop distance, after costs;
- reserve the risk of pending entries;
- at most two symbols, counting pending entries;
- gross exposure within equity;
- no averaging down, adding to a position or reversing;
- a daily loss limit that latches until the next session;
- block new exposure on unknown cost, short availability or order state.

It also asks the user to approve the exact daily loss formula in phase 2, without double counting. This change turns those rules into a pure, auditable policy that the backtest (phase 3), replay and Paper will all call.

## What Changes

- **`RiskSnapshot`** (input): the account as risk needs to see it.
  - Equity, the session day and realized net P&L today (after costs).
  - Open positions: symbol, direction, quantity, average entry, protective stop and a conservative mark.
  - Pending entries: symbol, direction, quantity, entry price and reserved risk.
  - Pending closes, plus the flags `daily_loss_latched`, `unknown_order_state` and `data_stale`.
  - The ledger (next change) will build it; tests build it by hand.
- **`CostEstimate`** (input, optional):
  - commission per share, minimum commission per order and adverse slippage in bps;
  - for sells, a regulatory fee estimate per share; for shorts, a locate cost per share.
  - `None` means unknown, and the entry is rejected (`block_on_unknown_cost`).
  - It is built by the phase 3 cost model, not here: `config/backtest.yaml` describes regulatory fees as a model name, not an amount, so converting it would mean inventing a rule.
- **`RiskPolicy.evaluate(intent, snapshot, costs, reference_price, short_availability)`** returns a `RiskAssessment`. The assessment holds:
  - the `RiskDecision`;
  - the risk reserved for the order;
  - a breakdown of the calculation (per-share risk, fixed costs, budget, the cap that bound, daily headroom), so every number can be audited.
- **Sizing (OPEN):**
  - `quantity = floor((budget − fixed costs) / per-share risk)`, where:
    - `budget = min(max_risk_per_trade, daily headroom)`;
    - per-share risk is the entry–stop distance plus adverse slippage on both prices, two per-share commissions and, for a short, the per-share regulatory fee and locate cost.
  - Then quantity is capped by the gross exposure limit, by the per-position limit (`max_position_equity_fraction`, 25 % of equity, approved by the user on 2026-12-21) and by what was requested.
  - The decision is ALLOW if at least 1 share remains, otherwise REJECT with every reason.
- **Gates (OPEN), all reasons collected:**
  - unknown cost;
  - price above `max_symbol_price`;
  - missing or invalid reference price for a MARKET entry, or stop on the wrong side of it;
  - a third symbol;
  - an existing position or pending entry in the same symbol (no adding, no reversal);
  - a short with unknown availability;
  - latched daily loss, unknown order state or stale data.
- **CLOSE intents:** allowed while blocked (`allow_protective_reductions_when_blocked`), but only up to the open quantity minus pending closes, in the position's direction. Anything more would be a reversal and is rejected.
- **Daily loss formula (for user approval), D4:**
  - `day_loss = −realized_net_today + Σ unrealized loss at the conservative mark (losses only)`. The limit latches when `day_loss ≥ daily_loss_limit`.
  - Headroom for a new entry: `daily_loss_limit − committed_loss`, where `committed_loss = −realized_net_today + Σ open worst case + Σ reserved risk of pending entries`.
  - Each position's worst case is `max(stop distance, current adverse move) × qty + estimated exit costs`, so an unrealized loss is never counted twice.
- `config/risk.yaml` gains `max_position_equity_fraction: "0.25"` (validated in `RiskConfig`: greater than 0 and at most 1). No new dependency.

## Capabilities

### New Capabilities
- `risk-sizing`: entry sizing, gates, reservations and close checks.
- `daily-loss-guard`: daily loss and committed loss formulas and the latch condition.

### Modified Capabilities
- None. `RiskDecision` and `OrderIntent` are used as they are.

## Impact

- `config/risk.yaml` and `RiskConfig` gain `max_position_equity_fraction`.
- New package `src/trading_bot_lab/risk/` (`snapshot.py`, `costs.py`, `policy.py`, `daily_loss.py`). Tests go in `tests/unit/risk/`.
- **Consequence to know:** with today's `config/backtest.yaml` (all costs `null`), every entry is rejected for unknown cost until cost estimates are approved, at the latest in phase 3. That is the configured fail-closed behaviour.
- Persisting the latch across restarts is phase 5. Session-time gates (regular session only, no new entries N minutes before close) go to the phase 3 runner, which has the calendar.
