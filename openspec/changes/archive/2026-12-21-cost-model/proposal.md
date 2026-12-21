## Why

Every cost in `config/backtest.yaml` is `null`, so `RiskPolicy` rejects every entry ("costs are unknown"), and nothing can be simulated. The first step of phase 3 is to have costs:
- approved by the user;
- marked as **hypotheses** until there is a real broker's fee schedule (ADR-011);
- turned into the `CostEstimate` that risk already consumes.

The backlog's `cost-fill-model` change is split in two, to keep each step small. This change is `cost-model`; `fill-model` comes next.

## What Changes

- **`backtest.yaml` costs:**
  - `regulatory_fees_model: str` becomes `regulatory_fee_per_share_sold: Decimal`, a single amount per share sold. That is simple, conservative and what `CostEstimate` already uses.
  - `locate_cost_per_share` becomes `locate_cost_bps`, a percentage of the price, which is how the user defines it.
  - A required `basis` field is added: `hypothesis` (not validated) or `broker_schedule` (taken from a real broker's fees), so reports can say where the costs come from.
- **Proposed values, `basis: hypothesis`, pending user approval:**

  | Field | Value | Note |
  |---|---|---|
  | `commission_per_share` | 0.005 | per share |
  | `min_commission_per_order` | 1.00 | minimum per order |
  | `regulatory_fee_per_share_sold` | 0.0003 | SEC + FINRA TAF approximated per share; sales only |
  | `spread_estimate_bps` | 40 | small caps < $8; half is paid on each crossing |
  | `adverse_slippage_bps` | 10 | on top of half the spread |
  | `locate_cost_bps` | 100 | 1 % of the entry price per short share (user, 2026-12-22, test value) |
  | `max_volume_participation_pct` | null | belongs to `fill-model` |

- **`cost_estimate(costs) -> CostEstimate | None`** (in `risk/costs.py`):
  - it builds the estimate for risk;
  - adverse slippage = `spread_estimate_bps / 2 + adverse_slippage_bps`;
  - it returns `None` when any required amount is unknown, so risk keeps rejecting (fail closed).
- **Shorts unblocked, which the user requires because the main strategies are shorts:**
  - `short.assume_unlimited_locates: true` (locate always available, a hypothesis approved by the user);
  - it requires `exploratory_scenarios_enabled: true`, so short results are never presented as certified;
  - `short_availability(short)` gives `AVAILABLE` under that assumption, otherwise `UNKNOWN`;
  - the risk policy adds the locate cost (`entry price × locate_cost_bps`) to each short share's risk.
- With these values, the worked example (entry 5.25, stop 5.00) sizes 44 shares (per-share risk 0.29105, budget 15 minus fixed costs 2.00) rather than 0. The short mirror (entry 5.25, stop 5.50) sizes 37 shares (per-share risk 0.34505, including 0.0525 of locate).

## Capabilities

### New Capabilities
- `cost-model`: cost basis, the per-share regulatory fee, locate as a percentage, the conversion to `CostEstimate`, assumed short availability, unknown costs.

### Modified Capabilities
- None as a spec delta. The `risk-sizing` behaviour changes in one place only: the locate cost for shorts is a percentage of the entry price instead of an amount per share. The `risk-sizing` spec does not fix the unit.

## Impact

- Code: `config/models.py` (`CostAssumptions`, `BacktestConfig`), `config/backtest.yaml`, `risk/costs.py` (`CostEstimate.locate_cost_bps`), `risk/policy.py` (locate as a percentage). Tests: `tests/unit/config/`, `tests/unit/risk/`, `tests/unit/ledger/`.
- Docs: `docs/trading-rules.md` (hypothesis costs), `docs/backlog/03-phase.md` (split into `cost-model` + `fill-model`).
- No new dependency and no network.
