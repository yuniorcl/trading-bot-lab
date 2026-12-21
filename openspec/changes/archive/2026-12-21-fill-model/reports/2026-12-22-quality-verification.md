# Quality verification: fill-model

Date: 2026-12-22. Branch: `feature/fill-model`. Run in the podman container (python 3.12, uv 0.14.0). No new dependencies.

## User decisions applied
- Participation: 10 % of each bar's volume (hypothesis).
- Explicit costs (commission, regulatory fee, locate) go in `Fill.commission` (D5).

## Commands and results

| Command | Result |
|---|---|
| `make lint` | All checks passed! |
| `make format-check` | 96 files already formatted |
| `make typecheck` (mypy strict) | Success: no issues found in 96 source files |
| `make test` (no network) | 765 passed: 729 existing + 36 new, counting parametrized cases |

## TDD cycle

| Step | Result |
|---|---|
| Red | Import error, because `trading_bot_lab.backtest` did not exist |
| First green | 764 passed + 1 failed. The failure was a test bug: it tried to move a SUBMIT_PENDING order to CANCELLED, which the domain forbids. The fixed test accepts the order first. |
| Final | 765 passed |

## Mutations
Each was restored afterwards (`cmp` with the backup).

| Mutation | Result |
|---|---|
| Limit fills on a touch | 1 failed |
| No stop-first ordering | 1 failed |
| Stop fills without adverse cost | 2 failed |
| Lookahead allowed (older bar accepted) | 1 failed |
| Minimum commission charged again on a partial fill | 1 failed |

## Traceability
Every `fill-model` scenario (14) has a test in `tests/unit/backtest/test_fill_model.py`, plus tests for:
- buy limits and buy stops (long and short paths);
- limits capped when marketable at the open;
- a participation budget that rounds to 0;
- the remaining quantity after earlier fills;
- invalid inputs;
- the repository participation value.

## Result
PASS. Applying fills to orders and to the ledger belongs to `backtest-runner`.
