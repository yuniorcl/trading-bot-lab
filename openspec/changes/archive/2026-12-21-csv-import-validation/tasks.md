## 0. Setup (MANDATORY - FIRST STEP)

- [x] 0.1 Create branch `feature/csv-import-validation` from `main` and verify that it is the current branch

## 1. Test fixtures

- [x] 1.1 Add `tests/fixtures/csv.py`: write canonical CSV text and rows to `tmp_path` from `synthetic_bar` values, or from raw strings for invalid rows

## 2. File-level validation (TDD)

- [x] 2.1 Write failing tests: valid file, wrong header (reordered and missing column), mixed timeframes, empty file, invalid UTF-8
- [x] 2.2 Implement `CANONICAL_HEADER`, `BarFileError`, `ImportResult` and the file-level checks in `import_bar_csv`

## 3. Row parsing and quarantine (TDD)

- [x] 3.1 Write failing tests: non-numeric price, timestamp without UTC designator, non-UTC offset, fractional and negative volume, invariant violation (reason carries the `InvalidBarError` message), availability delay
- [x] 3.2 Implement the strict parsing helpers (design D3) and `QuarantinedRow`

## 4. Duplicates, sessions and ordering (TDD)

- [x] 4.1 Write failing tests: exact duplicate, conflicting duplicate, holiday bar, weekend bar, out-of-coverage date, unordered input (sorted output plus counted out-of-order rows)
- [x] 4.2 Implement the duplicate policy (D4), the session check (D5) and ordering (D8)

## 5. Coverage report (TDD)

- [x] 5.1 Write failing tests: complete regular session (390/390, no gaps), a two-minute gap merged into one range, early close (210 expected), premarket-only day, counts by session, file SHA-256, feeds recorded, gap bars not created
- [x] 5.2 Implement `coverage.py` (D6) and attach `ImportReport` to `ImportResult`

## 6. Determinism (TDD)

- [x] 6.1 Write a failing test checking that a repeat import gives equal results and byte-identical serialised reports
- [x] 6.2 Make serialisation deterministic (D7, D8)

## 7. Report files and CLI (TDD)

- [x] 7.1 Write failing tests: write to an empty directory, refuse to overwrite, CLI exit codes 0, 2 and 1
- [x] 7.2 Implement `report_io.py`, `__main__.py` and the `make import-csv` target; run it once on a synthetic file in the offline container

## 8. Review existing tests (MANDATORY)

- [x] 8.1 Check that every spec scenario maps to at least one test, that no test only verifies mocks and that the earlier tests still pass

## 9. Quality verification and report (MANDATORY - AGENT MUST EXECUTE)

- [x] 9.1 Run `make check` (offline container); confirm the network guard is active
- [x] 9.2 Reproducibility: import the same synthetic file twice through the CLI and compare the hashes of `report.json`
- [x] 9.3 Write `openspec/changes/csv-import-validation/reports/YYYY-MM-DD-quality-verification.md`

## 10. Documentation (MANDATORY)

- [x] 10.1 Document canonical CSV v1 in `docs/data-and-execution.md` (format section) and `make import-csv` in the README
- [x] 10.2 Update `docs/status.md` and `docs/backlog/01-phase.md`
