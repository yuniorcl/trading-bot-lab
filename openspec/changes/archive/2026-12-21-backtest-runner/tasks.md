## 0. Setup (MANDATORY - FIRST STEP)

- [x] 0.1 Create branch `feature/backtest-runner` from `main` and verify that it is the current branch

## 1. Strategy port (TDD)

- [x] 1.1 Write failing tests for `EntryProposal` validation and the history passed to `on_bar`
- [x] 1.2 Implement `backtest/strategy.py`

## 2. Runner (TDD)

- [x] 2.1 Write failing tests for every `backtest-runner` scenario using scripted test strategies and hand-made bars
- [x] 2.2 Implement `backtest/runner.py` (D1–D8)

## 3. Review existing tests (MANDATORY)

- [x] 3.1 Every scenario maps to a test; no mocks; no network; earlier tests pass

## 4. Quality verification and report (MANDATORY - AGENT MUST EXECUTE)

- [x] 4.1 `make check`
- [x] 4.2 Write `openspec/changes/backtest-runner/reports/YYYY-MM-DD-quality-verification.md` and confirm it is tracked (`git ls-files`)

## 5. Documentation (MANDATORY)

- [x] 5.1 Describe the runner in `docs/architecture.md`; update `docs/status.md`, `docs/backlog/03-phase.md` and the status artifact
