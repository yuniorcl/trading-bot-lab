## 0. Setup (MANDATORY - FIRST STEP)

- [x] 0.1 Create branch `feature/market-replay` from `main` and verify that it is the current branch

## 1. Steppable session (refactor guarded by tests)

- [x] 1.1 Extract `BacktestSession` from the runner; `run_backtest` loops over it; every existing test stays green
- [x] 1.2 Write failing tests for manual entries, flatten and an optional strategy; implement them

## 2. Replay controller (TDD)

- [x] 2.1 Write failing tests for step, until, to_end, the view without lookahead, and replay equal to the backtest
- [x] 2.2 Implement `replay/replay.py`

## 3. Replay CLI (TDD)

- [x] 3.1 Write failing tests that drive the shell with a list of commands (no TTY)
- [x] 3.2 Implement `replay/shell.py`, `replay/__main__.py` and `make replay`

## 4. Review existing tests (MANDATORY)

- [x] 4.1 Every scenario maps to a test; no network; earlier tests pass unchanged

## 5. Quality verification and report (MANDATORY - AGENT MUST EXECUTE)

- [x] 5.1 `make check`
- [x] 5.2 Write `openspec/changes/market-replay/reports/YYYY-MM-DD-quality-verification.md` and confirm it is tracked (`git ls-files`)

## 6. Documentation (MANDATORY)

- [x] 6.1 Describe replay in `docs/architecture.md` and `docs/data-and-execution.md`; update `docs/status.md`, `docs/backlog/04-phase.md` and the status artifact
