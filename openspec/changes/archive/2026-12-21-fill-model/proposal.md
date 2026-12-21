## Why

The backtest needs to know **when and at what price** a working order fills against historical bars, without inventing fills and without seeing the future. `cost-model` already gives the costs; this change applies them to fill prices and fees, as `docs/validation.md` asks (spread and slippage live in the fill price, other costs are explicit).

## What Changes

- **`fill_orders(orders, bar, costs, participation_pct) -> tuple[Fill, ...]`** (`src/trading_bot_lab/backtest/fill_model.py`). This is a pure function that simulates one closed bar against the symbol's working orders.

  | Type | Fills when | Price |
  |---|---|---|
  | MARKET | at the bar's open | open with adverse cost |
  | LIMIT, marketable at the open | the open is at or better than the limit | open with adverse cost, never worse than the limit |
  | LIMIT, resting | the bar trades **through** the limit (a touch is not enough) | the limit |
  | STOP | the bar reaches the stop | stop with adverse cost, or the open with adverse cost if it gapped through |
  | STOP_LIMIT | not supported yet | refused (fail closed) |

  - **Adverse cost** is the same per-share slippage risk uses: half the spread plus slippage (30 bps with the repository costs).
- **Ambiguous bar (`conservative_stop_first`):** stops and market orders are filled before limits.
- **Participation:** the fills of a bar share a cap of `floor(volume × max_volume_participation_pct / 100)` shares. The rest stays working. A bar with volume 0 fills nothing, so a halt or gap never produces an invented fill.
- **Explicit fees in `Fill.commission`:**
  - the order's commission, with the minimum per order spread across its partial fills;
  - plus the regulatory fee on sells;
  - plus the locate (1 % of the fill price) on short entries.
- **No lookahead:** only bars that open at or after the order was submitted can fill it. `filled_at` is the bar's close, when the fill becomes known.
- **`backtest.yaml`:** `max_volume_participation_pct: 10`, a hypothesis pending user approval.

## Capabilities

### New Capabilities
- `fill-model`: bar-based fill rules, order of evaluation, participation, fees and timing.

### Modified Capabilities
- None.

## Impact

- New `src/trading_bot_lab/backtest/` package (`fill_model.py`). Tests in `tests/unit/backtest/`.
- `config/backtest.yaml`: participation value.
- No new dependency and no network. Applying fills to orders and to the ledger is `backtest-runner`'s job.
