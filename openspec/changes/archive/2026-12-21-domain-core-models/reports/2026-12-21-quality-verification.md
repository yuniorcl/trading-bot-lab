# Quality verification: domain-core-models

Date: 2026-12-21. Branch: `feature/domain-core-models`. Run in the podman container (python 3.12, uv 0.14.0). No new dependencies.

## Commands and results

| Command | Result |
|---|---|
| `make lint` | All checks passed! |
| `make format-check` | 65 files already formatted |
| `make typecheck` (mypy strict) | Success: no issues found in 65 source files. The first run found 2 `arg-type` errors in a test helper, fixed with `dataclasses.replace`. |
| `make test` (no network) | 387 passed: 242 existing + 145 new, counting parametrized cases |

## TDD cycle

| Block | Red | Green |
|---|---|---|
| 1 Trading intents | ImportError (`domain.trading`) | 312 passed |
| 2 Order lifecycle | ImportError (`domain.orders`) | 357 passed + 1 failed: a test bug, the helper converted `price` to `Decimal` before `Fill`. After the fix, 358 passed. |
| 3 Clock and queue | ImportError (`engine.clock`) | 371 passed |
| 3b Origin and signal reference | ImportError (`Origin`) | 387 passed. The first `make check` raised ruff I001 (import order), fixed with `ruff --fix`. |

## Spec adjustment during implementation
`Order.submit` also refuses a decision whose `requested_quantity` differs from the intent's `quantity`. This prevents authorising an order with a decision taken for a different size. The scenario was added to `order-lifecycle` and D4 was updated.

## Drift review against `docs/requirements.md` (requested by the user)
`OrderIntent` did not record who asked for it, which broke NFR03 and the architecture's `OrderIntent(strategy_version)`. With the user's approval, `Origin` (D9) and `Signal.signal_id` were added in this same change. Also found, and left out of this change:
- FR02 asks for corporate actions and adjustments, while the bars are raw with no split record. This is proposed as a phase 3 change, before multi-day backtests.

## Traceability
- Every scenario in `trading-intents` (18), `order-lifecycle` (11) and `virtual-clock` (6) has a test in `tests/unit/domain/test_trading.py`, `test_orders.py` or `tests/unit/engine/`.
- No mocks: the objects under test have no dependencies.
- No IO.

## Verify (`/opsx:verify`)

- **Completeness:** all tasks are done, and the 3 capabilities with their 32 scenarios each have tests.
- **WARNING, fixed:** `Order(...)` built directly skipped every rule. A probe in the container created `FILLED` with quantity −5 and no decision.
  - The order now keeps its `RiskDecision` and validates in `__post_init__` (D6b).
  - 8 red tests turned green, and the same probe is now refused with "status FILLED is inconsistent with 0 of 100 filled".
- **SUGGESTION, applied:** `Signal.evidence` accepted a mutable list. It must now be a tuple of text pairs (5 red tests turned green).
- **Result:** `make check` gives ruff OK, mypy strict OK and 400 passed.

## Result
PASS.
