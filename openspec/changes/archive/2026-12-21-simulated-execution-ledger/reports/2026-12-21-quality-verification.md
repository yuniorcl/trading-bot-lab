# Quality verification: simulated-execution-ledger

Date: 2026-12-21. Branch: `feature/simulated-execution-ledger`. Run in the podman container (python 3.12, uv 0.14.0). No new dependencies.

## User decisions applied
- FIFO lots.
- Equity excludes unrealized P&L.
- Commissions are accrued when the fill is recorded.
- The latch is set by command and cleared by a later session.

## Commands and results

| Command | Result |
|---|---|
| `make lint` | All checks passed! I001 (import order) was fixed with `ruff --fix`. |
| `make format-check` | 84 files already formatted |
| `make typecheck` (mypy strict) | Success: no issues found in 84 source files. Fixed before that: one loop variable reused with two record types, and one unused `type: ignore`. |
| `make test` (no network) | 558 passed: 505 existing + 53 new, counting parametrized cases |

## TDD cycle

| Block | Red | Green |
|---|---|---|
| 1 Position | ImportError (`domain.position`) | 518 passed + 1 failed: the error message did not name the direction. After clarifying it, 519 passed. |
| D10 Snapshot rule | 1 failed (partially filled entry refused) | 521 passed |
| 2 Ledger orders, fills, reserves | ImportError (`ledger.ledger`) | 547 passed |
| 3 Marks, stops, session, latch, end-to-end | Green at birth: the block 2 implementation already covered it | 558 passed |

**Mutations for the tests that were green at birth,** each restored after the run:
- equity counting unrealized P&L: 1 failed;
- the latch surviving a new session: 1 failed;
- the reserve not shrinking after a partial fill: 1 failed.

## Adjustment to an archived change (D10)
A partially filled entry is both an open position and a pending entry in the same symbol. `RiskSnapshot` now accepts that when both have the same direction. The rule it relaxes, one row per symbol across both collections, was in no spec, only in the design, code and one test of `risk-sizing-policy`. The policy gate is unchanged.

## Removed test
`test_should_not_need_position_error_for_valid_flows` only checked a class hierarchy, so it tested no behaviour.

## Traceability
- Every scenario of `position-accounting` (5) and `execution-ledger` (11) has a test in `tests/unit/domain/test_position.py` or `tests/unit/ledger/`.
- Every refused operation checks that the snapshot is unchanged (atomicity).
- The end-to-end test runs risk → order → ledger → risk again: the second entry in the same symbol is rejected.

## Result
PASS.
