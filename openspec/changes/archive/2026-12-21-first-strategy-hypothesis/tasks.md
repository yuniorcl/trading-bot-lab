## 0. Setup (MANDATORY - FIRST STEP)

- [x] 0.1 Create branch `feature/first-strategy-hypothesis` from `main` and verify that it is the current branch

## 1. Strategy config (TDD)

- [x] 1.1 Write failing tests for `LowerHighShortConfig` (valid file, null rule, unknown field)
- [x] 1.2 Implement the model and fill `config/strategies/lower-high-short.yaml` (version 0.1.0, DRAFT)

## 2. Lower High SHORT (TDD)

- [x] 2.1 Write failing tests with hand-made bars for every `lower-high-short` scenario
- [x] 2.2 Implement `strategies/lower_high_short.py`

## 3. Backtest command (TDD)

- [x] 3.1 Write failing end-to-end tests on a temporary store, config and watchlist
- [x] 3.2 Implement `backtest/cli.py`, `backtest/__main__.py` and `make backtest`

## 4. Review existing tests (MANDATORY)

- [x] 4.1 Every scenario maps to a test; no network; earlier tests pass

## 5. Quality verification and report (MANDATORY - AGENT MUST EXECUTE)

- [x] 5.1 `make check`
- [x] 5.2 First run on CSBR 2026-12-18 with the user's watchlist; record the command and the summary (no invented results)
- [x] 5.3 Write `openspec/changes/first-strategy-hypothesis/reports/YYYY-MM-DD-quality-verification.md` and confirm it is tracked (`git ls-files`)

## 6. Documentation (MANDATORY)

- [x] 6.1 Describe the strategy in `docs/trading-rules.md` and the command in `docs/data-and-execution.md`; update `docs/architecture.md`, `docs/status.md`, `docs/backlog/03-phase.md` and the status artifact
