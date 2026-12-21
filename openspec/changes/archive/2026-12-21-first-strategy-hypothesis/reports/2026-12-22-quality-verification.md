# Quality verification: first-strategy-hypothesis

Date: 2026-12-22. Branch: `feature/first-strategy-hypothesis`. Run in the podman container (python 3.12, uv 0.14.0). No new dependencies. No network.

## User decisions applied (2026-12-22)
- Swing high: 2 bars on each side; confirmed when the 2nd later bar closes.
- Entry: close below the support of a lower high. Stop: lower high + 0.01.
- Gap and float come from the watchlist; the strategy filters price 0.50–8.00 and below VWAP.
- Exits: 50 % at 1R, 50 % at 2R, breakeven after the first target. Entries 09:35–15:30 ET, time exit 15:45 ET, one trade per symbol and day.
- CSBR 2026-12-18 was selected in premarket (user's answer). Watchlist row: `selected_at` 14:00 UTC (09:00 ET), stored in `data/watchlists/csbr-2026-12-18.csv`, outside git.

## Commands and results

| Command | Result |
|---|---|
| `make lint` | All checks passed! (one E501 in a docstring fixed) |
| `make format-check` | 117 files already formatted |
| `make typecheck` (mypy strict) | Success: no issues found in 117 source files |
| `make test` (no network) | 831 passed: 809 existing + 22 new |
| `make check-watchlist FILE=data/watchlists/csbr-2026-12-18.csv` | 1 entry, 1 trading day; sha256 `92911bd8…c3d7` |
| `make backtest RUN=lhs-csbr-2026-12-18 WATCHLIST=data/watchlists/csbr-2026-12-18.csv STRATEGY=config/strategies/lower-high-short.yaml` | Exit 0. `bars: 14, closed trades: 0, open at the end: 0, net: 0`. Report in `reports/backtests/lhs-csbr-2026-12-18/` (outside git). |

## First run: what it shows
- **Data:** the stored CSBR day has **13 regular-session bars of 390** (11 gaps) plus 1 after-hours bar, as its store manifest already said in phase 1. Alpaca only returns minutes with trades, and CSBR barely traded that day.
- **Result:** with 13 scattered bars no lower high forms, so 0 entries proposed and 0 trades.
- **What it proves:** the pipeline works end to end on real stored data (config → watchlist → store → runner → metrics → report). The manifest says `certified: false` with its three reasons.
- **What it does not prove:** anything about the strategy. There is no result to evaluate, and none has been invented.
- **Commit in the manifest:** `73ee70e-dirty`, because the run happened before this change was committed. That is the expected marker.

## TDD cycle
- Strategy config: the tests and the model were written in the same step, so they were never seen failing. The mutation pass covers them afterwards.
- Strategy and command: red with import errors before the code existed, then green.

## Mutations
Each was restored afterwards.

| Mutation | First run | After new tests |
|---|---|---|
| Ties count as swings | 1 failed | — |
| Trigger on the bar that confirms the swing | **0 failed** | 1 failed |
| No invalidation at the stop | 1 failed | — |
| Any close below the support, not the first | **0 failed** | 1 failed |
| No VWAP filter | 1 failed | — |
| Several entries per day | 1 failed | — |
| Swings use earlier days | **0 failed** | 1 failed |
| Watchlist ignored | 1 failed | — |
| Dataset fingerprint ignores the watchlist | 1 failed | — |

## Traceability
Every scenario of `lower-high-short` and `backtest-cli` has a test:
- `tests/unit/strategies/test_config.py` and `test_lower_high_short.py`;
- `tests/unit/backtest/test_cli.py`, which runs end to end on a temporary store, watchlist and report.

The spec scenario time was aligned with its test: 09:40 ET.

## Known limits
- Swings are computed over the bars that exist. Days with gaps change neighbour bars. This is recorded in the design risks.
- One stored day only. A meaningful backtest needs full sessions of active small caps, selected point-in-time (`docs/validation.md`: 300+ closed trades).

## Result
PASS for the change. No strategy result yet, because of insufficient data.
