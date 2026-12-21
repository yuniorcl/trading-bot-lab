## 0. Setup (MANDATORY - FIRST STEP)

- [x] 0.1 Create branch `feature/fill-model` from `main` and verify that it is the current branch

## 1. Fill rules (TDD)

- [x] 1.1 Write failing tests for every `fill-model` scenario (market, limit, stop, gaps, STOP_LIMIT, participation, ordering, fees, timing, inputs), long and short
- [x] 1.2 Implement `backtest/fill_model.py` (D1–D7) and set `max_volume_participation_pct` in `config/backtest.yaml`

## 2. Review existing tests (MANDATORY)

- [x] 2.1 Every scenario maps to a test; no network; earlier tests pass

## 3. Quality verification and report (MANDATORY - AGENT MUST EXECUTE)

- [x] 3.1 `make check`
- [x] 3.2 Write `openspec/changes/fill-model/reports/YYYY-MM-DD-quality-verification.md` and confirm it is tracked (`git ls-files`)

## 4. Documentation (MANDATORY)

- [x] 4.1 Describe the fill model in `docs/architecture.md`; update `docs/status.md`, `docs/backlog/03-phase.md` and the status artifact
