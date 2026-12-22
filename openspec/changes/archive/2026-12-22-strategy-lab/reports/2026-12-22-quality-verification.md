# Quality verification: strategy-lab

Date: 2026-12-22. Branch: `feature/strategy-lab`. Run in the podman container (python 3.12, uv 0.14.0).

## User decisions applied
- **ADR-012 accepted.** The UI may run historical simulations in-process. Its only write is saving a lab run to `reports/lab/`.
- **Data download approved.** Symbols and days chosen by the user:
  - 2026-12-18: OMSW, BDRX, JUNS;
  - 2026-12-17: WIMI, BNKK, XHG.

## Data (network, approved)

| Command | Result |
|---|---|
| `make fetch-bars SYMBOLS=OMSW,BDRX,JUNS START=2026-12-18T09:00:00Z END=2026-12-19T00:59:00Z OUT=data/raw/alpaca/lab-2026-12-18` | complete, 1 page |
| `make fetch-bars SYMBOLS=WIMI,BNKK,XHG START=2026-12-17T09:00:00Z END=2026-12-18T00:59:00Z OUT=data/raw/alpaca/lab-2026-12-17` | complete, 1 page |
| `make convert-bars` (both) | 2531 and 2092 bars, 0 quarantined |
| `make store-bars` (both) | 6 new partitions |

Regular-session coverage:

| Symbol | Day | Regular bars | Volume (regular) |
|---|---|---|---|
| JUNS | 2026-12-18 | 390/390 | 86,222,405 |
| OMSW | 2026-12-18 | 382/390 | 134,048,306 |
| BDRX | 2026-12-18 | 376/390 | 31,695,077 |
| BNKK | 2026-12-17 | 390/390 | 31,193,792 |
| XHG | 2026-12-17 | 382/390 | 37,115,159 |
| WIMI | 2026-12-17 | 273/390 | 66,065,877 (flagged incomplete) |

Finding: the earlier day, CSBR 2026-12-18, traded only 8,562 shares in 14 bars. The download was complete; the stock barely traded that day.

## Commands and results

| Command | Result |
|---|---|
| `make lint` | All checks passed! |
| `make format-check` | 137 files already formatted |
| `make typecheck` (mypy strict) | Success: no issues found in 137 source files |
| `make test` (no network) | 883 passed: 869 earlier + 14 new |
| `openspec validate strategy-lab --strict` | valid |
| `podman compose up -d ui` + health | `ok`; port `127.0.0.1:8501` only |
| Chrome at http://localhost:8501, Laboratorio | Ran BDRX 2026-12-18: one short, stopped out, drawn with entry, fills and the stop segment. Ran JUNS: the comparison listed the change ("día"). |

## TDD
- **Tests written first and seen red (import error):** `test_lab.py`, the manifest test, the lab listing test and the 3 new `AppTest` tests.
- **Added after the browser check** (display only, no test): money to the cent and trade times in New York time.

## Mutations
Each was restored afterwards.

| Mutation | Result |
|---|---|
| Lab run not marked as not point-in-time | 1 failed |
| Stop-offset override ignored | 2 failed |
| Incomplete day not flagged | 1 failed |
| Eligibility ignores the symbol | survived: the check was dead code, so it was removed (design D7) |
| Strategy config not recorded in the manifest | 2 failed |
| Invalid parameters not caught by the page | 1 failed |

## First run with full data
Default parameters (Lower High SHORT 0.1.0), simulated, not certified. Times are ET.

| Day | Trade | Net | R |
|---|---|---|---|
| BDRX 2026-12-18 | short 09:44 → stopped 12:37 | −14.93 | −1.24 |
| BNKK 2026-12-17 | short 09:49 → stopped 09:53 | −13.47 | −1.37 |
| JUNS 2026-12-18 | short 09:58 → stopped 10:02 | −14.88 | −1.42 |
| OMSW 2026-12-18 | short 10:14 → stopped 10:32 | −14.08 | −1.28 |
| WIMI 2026-12-17 | short 10:10 → closed 10:33 | +0.66 | +0.06 |
| XHG 2026-12-17 | short 10:09 → closed 10:44 | +12.95 | +1.21 |
| CSBR 2026-12-18 | no entry (13 bars) | 0.00 | — |

Total: −43.75 USD simulated over 6 trades. Six days are far too few to judge the rule. Losses go beyond −1R because of the costs (30 bps adverse slippage and the 1 % locate hypothesis) and fills past the stop.

## Traceability
- Every `strategy-lab` scenario has a test in `tests/unit/dashboard/test_lab.py`.
- The modified `dashboard-readonly` and `backtest-metrics-report` scenarios are covered by:
  - `tests/unit/dashboard/test_runs.py`;
  - `tests/unit/dashboard/test_app.py`;
  - `tests/unit/backtest/test_report.py`.

## Known limits
- One symbol-day per lab run.
- Lab runs are kept per browser session and lost on reload unless saved.
- Bar-by-bar replay in the UI comes with the next change, `visual-replay`.

## Result
PASS.
