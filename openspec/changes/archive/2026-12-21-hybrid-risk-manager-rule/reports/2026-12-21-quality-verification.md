# Quality verification: hybrid-risk-manager-rule

Date: 2026-12-21. Branch: `feature/hybrid-risk-manager-rule`. Run in the podman container (python 3.12, uv 0.14.0). No new dependencies.

## User decisions applied
- D1: the rule returns desired state, not commands.
- D2/D3: triggered targets act as a simulated OCO, with breach protection.
- D4: targets trigger only after the entry order ends.
- D7: suspension keeps a protective stop capped at the observed quantity.
- ADR-011 (ACEPTADO): broker independence and nothing paid until validation.

## Commands and results

| Command | Result |
|---|---|
| `make lint` | All checks passed! Fixed along the way: RUF007 (`itertools.pairwise`) and I001 (`ruff --fix`). S311 is silenced inline in the test only, because seeded `random` generates the test paths and is not used for cryptography. |
| `make format-check` | 91 files already formatted |
| `make typecheck` (mypy strict) | Success: no issues found in 91 source files |
| `make test` (no network) | 705 passed: 558 existing + 147 new, counting parametrized cases |

## TDD cycle

| Block | Red | Green |
|---|---|---|
| Plan and rule | ImportError (`trading_bot_lab.hybrid`) | 705 passed on the first implementation |

Because the rule was green on its first run, these mutations check that the tests measure something. Each was restored afterwards (`cmp` with the backup).

| Mutation | Result |
|---|---|
| Stop covers the whole position (oversell) | 34 failed |
| Target prices rounded away from the entry | 2 failed |
| No breach protection | 3 failed |
| Targets trigger while the entry is still working | 1 failed |
| Target quantities not capped by the position | 18 failed |
| Breakeven assigned without `max`/`min` | 0 failed: an **equivalent** mutant. The stop starts protective (otherwise the plan suspends) and only breakeven moves it, so breakeven is always at least as protective. The `max`/`min` stays as a defensive guard. |

## Property check
80 paths (40 seeds × long/short). Each has random entry fills, simultaneous random fills of every desired order, a random walk of the mark and the time exit. After every step the tests check that the desired quantity is at most the position, that the position never goes negative and that no order has a quantity of 0.

## Traceability
- Every `hybrid-exit-rule` scenario (17) has a test in `tests/unit/hybrid/`.
- No mocks and no network.
- The rule does not create `OrderIntent`s and calls no broker.

## Result
PASS.
