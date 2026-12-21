## 0. Setup (MANDATORY - FIRST STEP)

- [x] 0.1 Create branch `feature/backtest-metrics-report` from `main` and verify that it is the current branch

## 1. Trades (TDD)

- [x] 1.1 Write failing tests for trades, open trades, R and MAE/MFE
- [x] 1.2 Implement `backtest/trades.py`

## 2. Metrics (TDD)

- [x] 2.1 Write failing tests for the metrics, undefined ratios, drawdown and breakdowns
- [x] 2.2 Implement `backtest/metrics.py`

## 3. Manifest and report (TDD)

- [x] 3.1 Write failing tests for the manifest, certification, config hash, byte-stable files and no overwrite
- [x] 3.2 Implement `backtest/manifest.py` and `backtest/report.py`

## 4. Review existing tests (MANDATORY)

- [x] 4.1 Every scenario maps to a test; an end-to-end test runs `run_backtest` and writes its report; earlier tests pass

## 5. Quality verification and report (MANDATORY - AGENT MUST EXECUTE)

- [x] 5.1 `make check`
- [x] 5.2 Write `openspec/changes/backtest-metrics-report/reports/YYYY-MM-DD-quality-verification.md` and confirm it is tracked (`git ls-files`)

## 6. Documentation (MANDATORY)

- [x] 6.1 Describe the metrics and the report in `docs/architecture.md`; update `docs/status.md`, `docs/backlog/03-phase.md` and the status artifact
