# Quality verification: risk-sizing-policy

Date: 2026-12-21. Branch: `feature/risk-sizing-policy`. Run in the podman container (python 3.12, uv 0.14.0). No new dependencies.

## User decisions applied
- Daily loss formula D4: the day loss drives the latch, and the committed loss drives the headroom.
- Per-position cap of 25 % of equity: `max_position_equity_fraction: "0.25"` in `config/risk.yaml` and in `RiskConfig`, where 0 < x ≤ 1.
- Fixed 15 USD per trade.
- Testing SPY/AAPL and an earlier walk-forward go to ADRs in phase 3.

## Commands and results

| Command | Result |
|---|---|
| `make lint` | All checks passed! The first run raised I001 (import order), fixed with `ruff --fix`. |
| `make format-check` | 76 files already formatted |
| `make typecheck` (mypy strict) | Success: no issues found in 76 source files. Three errors were fixed first: two came from unpacking tuples of two row types, one from a deliberately invalid argument in a test. |
| `make test` (no network) | 505 passed: 400 existing + 105 new, counting parametrized cases |

## TDD cycle

| Block | Red | Green |
|---|---|---|
| 1 Inputs (config, limits, costs, snapshot) | ImportError (`risk`) | 451 passed |
| 2 Daily loss guard | ImportError (`risk.daily_loss`) | 469 passed |
| 3 Policy (sizing, gates, closes) | ImportError (`risk.policy`) | 504 passed + 1 failed. The test's own arithmetic was wrong: entry 7.90 with stop 1.00 still fits 1 share. Replaced by a case where fixed costs use up the headroom, then 505 passed. |

## Corrections to the approved design during implementation
1. **`cost_estimate_from_config` removed.** `config/backtest.yaml` describes regulatory fees with a model name, not an amount, so converting it would mean inventing a rule. The phase 3 cost model will build `CostEstimate`. Proposal and tasks were updated.
2. **The snapshot no longer requires the stop to be on the losing side of the average entry.** That check would have rejected stops moved to breakeven or beyond, which `docs/trading-rules.md` allows after a partial exit. D4's `max(0, …)` handles them (no committed loss). Tests and a spec scenario were added, and the design was updated.

## Worked example (assumed costs, not approved)
LONG LIMIT at 5.25 with a stop at 5.00 and equity 3000:
- per-share risk 0.27045, fixed costs 2.00;
- risk size 48, exposure size 571, position size 142;
- result: ALLOW for 48 shares with a reserved risk of 14.98160.

## Traceability
- Every scenario of `risk-sizing` (16) and `daily-loss-guard` (8) has a test in `tests/unit/risk/`.
- No mocks: the policy is pure.
- Test cost values are labelled as assumptions in `tests/unit/risk/builders.py`.

## Result
PASS.
