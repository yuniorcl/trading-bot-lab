# Quality verification: backtest-metrics-report

Date: 2026-12-22. Branch: `feature/backtest-metrics-report`. Run in the podman container (python 3.12, uv 0.14.0). No new dependencies.

## User decisions applied
- D1: a trade runs from flat to flat, per symbol.
- D2: initial risk = |average entry − declared stop| × quantity, without costs.
- D3: MAE/MFE from the high and low of the bars of the trade, entry and exit bars included, flagged as approximate.

## Additions during implementation
- **`BacktestResult.entries_proposed`** (backtest-runner, MODIFIED). Rejected entries never become orders, so without this count they could not be counted.
- **Rounding:** derived figures (ratios, averages, R, drawdown %) are rounded half-even to 4 decimals. Sums of money stay exact. Recorded in design D4.

## Commands and results

| Command | Result |
|---|---|
| `make lint` | All checks passed! (one E501 in a docstring fixed) |
| `make format-check` | 108 files already formatted |
| `make typecheck` (mypy strict) | Success: no issues found in 108 source files |
| `make test` (no network) | 809 passed: 792 existing + 17 new |

## TDD cycle
- **Red:** 3 collection errors, because the modules did not exist.
- **First green:** 1 failure. The expected R of the short trade in the test was miscalculated by hand: −13.10 / 11.10 = −1.1802, not −1.1622. The test was corrected; the code was right.

## Mutations
Each was restored afterwards.

| Mutation | Result |
|---|---|
| Net P&L without fees | 2 failed |
| MAE/MFE take bars of other symbols | 1 failed |
| Drawdown without tracking the peak | 1 failed |
| Undefined profit factor becomes 0 | 2 failed |
| Report overwrites existing files | 1 failed |
| Hypothesis costs no longer block certification | 1 failed |

## Traceability
- Every `backtest-metrics-report` scenario has a test:
  - `test_trades.py`: long, short, open trade, excursions;
  - `test_metrics.py`: profit factor, no losers, drawdown;
  - `test_report.py`: exploratory, config hash, same bytes, refuses to overwrite.
- The modified runner scenario is covered by `test_should_count_entries_proposed_rejected_and_filled`.
- An end-to-end test runs `run_backtest` and writes its report.

## Known limits
- Fees per fill are one total (commission + regulatory + locate). They are not split in the report.
- No bootstrap, baselines or stress scenarios yet: those belong to the validation protocol.

## Result
PASS.
