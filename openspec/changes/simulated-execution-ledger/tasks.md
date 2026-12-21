## 0. Setup (MANDATORY - FIRST STEP)

- [x] 0.1 Create branch `feature/simulated-execution-ledger` from `main` and verify that it is the current branch

## 1. Position accounting (TDD)

- [x] 1.1 Write failing tests for every `position-accounting` scenario, plus invalid lots, short unrealized P&L and the flat position
- [x] 1.2 Implement `domain/position.py` (D1, D2)

## 2. Ledger: orders, fills and reservations (TDD)

- [x] 2.1 Write failing tests for the `execution-ledger` requirements on submission, status, fills and reservations, including atomicity after every refused operation
- [x] 2.2 Implement `ledger/ledger.py` (D3, D5, D8, D9)

## 3. Ledger: snapshot, marks, stops, session and latch (TDD)

- [x] 3.1 Write failing tests for the snapshot, mark, stop, session and latch scenarios, plus an end-to-end check: risk sizes an entry from the ledger snapshot and the ledger records it
- [x] 3.2 Implement them (D4, D6, D7)

## 4. Review existing tests (MANDATORY)

- [x] 4.1 Every spec scenario maps to a test; no mocks; no network; earlier tests pass

## 5. Quality verification and report (MANDATORY - AGENT MUST EXECUTE)

- [x] 5.1 `make check`
- [x] 5.2 Write `openspec/changes/simulated-execution-ledger/reports/YYYY-MM-DD-quality-verification.md` and confirm it is tracked (`git ls-files`)

## 6. Documentation (MANDATORY)

- [x] 6.1 Describe the ledger in `docs/architecture.md` (implemented section)
- [x] 6.2 Update `docs/status.md`, `docs/backlog/02-phase.md` and the status artifact
