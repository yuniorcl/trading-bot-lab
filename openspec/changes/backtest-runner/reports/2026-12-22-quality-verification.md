# Quality verification: backtest-runner

Date: 2026-12-22. Branch: `feature/backtest-runner`. Run in the podman container (python 3.12, uv 0.14.0). No new dependencies.

## User decisions applied
- D2: two marks. Risk uses the bar's adverse extreme; the exit rule uses the close.
- D3: the protective stop is attached and evaluated in the entry bar.
- D5: on a new day, DAY orders expire, a new ledger session starts and plans still open are suspended.

## Commands and results

| Command | Result |
|---|---|
| `make lint` | All checks passed! Imports sorted with `ruff --fix`. |
| `make format-check` | 101 files already formatted |
| `make typecheck` (mypy strict) | Success: no issues found in 101 source files |
| `make test` (no network) | 792 passed: 765 existing + 27 new, counting parametrized cases |

## TDD cycle

| Step | Result |
|---|---|
| Red | Import error, because `backtest.runner` and `backtest.strategy` did not exist |
| First green | 790 passed on the first implementation |

## Mutations
Each was restored afterwards (`cmp` with the backup).

| Mutation | First run | After new tests |
|---|---|---|
| No `submitted_at ≤ open_at` filter | **0 failed** | 1 failed (new test with delayed `available_at`) |
| Attached stop not evaluated in the entry bar | 1 failed | — |
| Mark at the close instead of the adverse extreme | **0 failed** | 2 failed (new mark checks, long and short) |
| A changed exit is never replaced | 2 failed | — |
| History includes other symbols | 1 failed | — |
| DAY orders never expire | 1 failed | — |

Two mutants survived the first run, so two tests and one assertion were added before closing the change.

## Traceability
- Every `backtest-runner` scenario (10) has a test in `tests/unit/backtest/test_runner.py` or `test_strategy.py`.
- Extra tests cover:
  - short sizing with locate;
  - order by time and then symbol;
  - delayed availability;
  - marks for long and short;
  - pending closes never above the position at any point.
- The strategies are scripted classes, with no mocks and no network.

## Known limits
- Shares filled by a later partial entry fill are protected from the next bar, not the same bar. Only the first fill gets an attached stop in its own bar.
- No real data run yet: that comes with `first-strategy-hypothesis`.

## Result
PASS.
