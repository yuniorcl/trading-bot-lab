# Quality verification: cost-model

Date: 2026-12-22. Branch: `feature/cost-model`. Run in the podman container (python 3.12, uv 0.14.0). No new dependencies.

## User decisions applied
- Hypothesis costs: commission 0.005/share with a 1.00 minimum, regulatory fee 0.0003/share sold, spread 40 bps, slippage 10 bps.
- Locate at 1 % of the entry price (100 bps), for testing only.
- Shorts unblocked with locates assumed always available. This makes the run exploratory (D6).

## Commands and results

| Command | Result |
|---|---|
| `make lint` | All checks passed! Imports sorted with `ruff --fix`. |
| `make format-check` | 92 files already formatted |
| `make typecheck` (mypy strict) | Success: no issues found in 92 source files |
| `make test` (no network) | 729 passed |

## TDD cycle
- **Red:** 5 collection errors, because `cost_estimate`, `short_availability` and `locate_cost_bps` did not exist.
- **Changes to existing tests:**
  - `locate_cost_per_share` was renamed to `locate_cost_bps` in the risk and ledger builders.
  - The policy's short sizing test now uses 100 bps: per-share risk 0.32345, 40 shares.
  - The "cost unknown" config test now sets the value to `null` itself, because the repository config is no longer `null`.
- **Green:** 729 passed.

## Mutations
Each was restored afterwards (`cmp` with the backup).

| Mutation | Result |
|---|---|
| Spread not folded into slippage | 3 failed |
| Locate not added to a short's risk | 2 failed |

## Worked examples with the repository configuration
- **Long** LIMIT 5.25, stop 5.00: per-share risk 0.29105, 44 shares.
- **Short** LIMIT 5.25, stop 5.50: per-share risk 0.34505, including 0.0525 of locate, 37 shares.

## Traceability
Every `cost-model` scenario (10) has a test in `tests/unit/config/test_loader.py` or `tests/unit/risk/test_cost_model.py`.

## Result
PASS. Results with shorts are exploratory until there is real locate data.
