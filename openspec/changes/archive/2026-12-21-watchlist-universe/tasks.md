## 0. Setup (MANDATORY - FIRST STEP)

- [x] 0.1 Create branch `feature/watchlist-universe` from `main` and verify that it is the current branch

## 1. Loading and validation (TDD)

- [x] 1.1 Write failing tests: valid file, unknown float, wrong header, empty file, invalid UTF-8, each invalid-row rule (column count, symbol, date, timestamp, source, non-trading day, hindsight, future float, partial float, non-positive float, duplicate), several problems in one error, file hash
- [x] 1.2 Implement `watchlist.py` loader and dataclasses (D1–D3, D5)

## 2. Eligibility (TDD)

- [x] 2.1 Write failing tests: symbols of a day, before selection, after selection, other day, non-UTC instant rejected
- [x] 2.2 Implement `symbols_for` and `is_eligible` (D4)

## 3. CLI and Makefile

- [x] 3.1 Write failing tests: summary and exit 0, problems and exit 1
- [x] 3.2 Implement `watchlist_cli.py` and `make check-watchlist`; check a sample watchlist in `data/watchlists/`

## 4. Review existing tests (MANDATORY)

- [x] 4.1 Every spec scenario maps to a test; no network; earlier tests pass

## 5. Quality verification and report (MANDATORY - AGENT MUST EXECUTE)

- [x] 5.1 `make check`
- [x] 5.2 Write `openspec/changes/watchlist-universe/reports/YYYY-MM-DD-quality-verification.md` and confirm it is tracked (`git ls-files`)

## 6. Documentation (MANDATORY)

- [x] 6.1 Document `watchlist/1` and `make check-watchlist` in `docs/data-and-execution.md` and the README
- [x] 6.2 Update `docs/status.md` and `docs/backlog/01-phase.md`
