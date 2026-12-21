## 0. Setup (MANDATORY - FIRST STEP)

- [x] 0.1 Create branch `feature/hybrid-risk-manager-rule` from `main` and verify that it is the current branch

## 1. Exit plan (TDD)

- [x] 1.1 Write failing tests for plan validation (targets, fractions, stop price, max quantity, UTC, identifiers)
- [x] 1.2 Implement `hybrid/plan.py`

## 2. Step rule (TDD)

- [x] 2.1 Write failing tests for every `hybrid-exit-rule` scenario (long and short), plus a property check that the no-oversell invariant holds on generated observation sequences
- [x] 2.2 Implement `hybrid/rule.py` (D1–D8)

## 3. Review existing tests (MANDATORY)

- [x] 3.1 Every spec scenario maps to a test; no mocks; no network; earlier tests pass

## 4. Quality verification and report (MANDATORY - AGENT MUST EXECUTE)

- [x] 4.1 `make check`
- [x] 4.2 Write `openspec/changes/hybrid-risk-manager-rule/reports/YYYY-MM-DD-quality-verification.md` and confirm it is tracked (`git ls-files`)

## 5. Documentation (MANDATORY)

- [x] 5.1 Describe the hybrid rule in `docs/architecture.md` (implemented section)
- [x] 5.2 Update `docs/status.md`, `docs/backlog/02-phase.md` (and close phase 2 if every change is archived, with user approval) and the status artifact
