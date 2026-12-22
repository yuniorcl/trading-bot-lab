## 0. Setup (MANDATORY - FIRST STEP)

- [x] 0.1 Create branch `feature/dashboard-readonly` from `main` and verify that it is the current branch

## 1. Dependencies (needs the user's approval: network)

- [x] 1.1 Add `streamlit` and `plotly` to `pyproject.toml`; `make lock` and `make sync` in the container; record versions

## 2. orders.csv (TDD)

- [x] 2.1 Write failing tests for `orders.csv` (content, order, byte-stable); implement in `backtest/report.py`

## 3. Read model (TDD)

- [x] 3.1 Write failing tests for listing runs, incomplete folders and parsing every file; implement `dashboard/runs.py`

## 4. Charts (TDD)

- [x] 4.1 Write failing tests for candlesticks, VWAP, markers by origin, fills, stop and target segments, equity and the no-orders case; implement `dashboard/charts.py`

## 5. App and service (TDD)

- [x] 5.1 Write failing `AppTest` tests (banner on each page, run list, comparison differences); implement `dashboard/app.py`
- [x] 5.2 Add the `ui` service (127.0.0.1:8501, read-only mounts, no telemetry) and `make ui`; open it locally and check it

## 6. Review existing tests (MANDATORY)

- [x] 6.1 Every scenario maps to a test; no network in tests; earlier tests pass

## 7. Quality verification and report (MANDATORY - AGENT MUST EXECUTE)

- [x] 7.1 `make check`
- [x] 7.2 Write `openspec/changes/dashboard-readonly/reports/YYYY-MM-DD-quality-verification.md` and confirm it is tracked (`git ls-files`)

## 8. Documentation (MANDATORY)

- [x] 8.1 Describe the UI in `docs/architecture.md`, `docs/data-and-execution.md` and `docs/security.md`; update `docs/status.md`, `docs/backlog/04-phase.md` and the status artifact
