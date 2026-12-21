## 0. Setup (MANDATORY - FIRST STEP)

- [x] 0.1 Create branch `feature/historical-store` from `main` and verify that it is the current branch

## 1. Dependency and spike

- [x] 1.1 `uv add duckdb` in the `lab` container (network, approved with this change); `make sync`
- [x] 1.2 Spike in the offline container: write the same rows twice to Parquet and compare bytes; round-trip `DECIMAL(20,8)` and `TIMESTAMPTZ`. Record the result; stop and ask if bytes differ

## 2. Aggregation (TDD)

- [x] 2.1 Write failing tests: full bucket, sparse bucket, bucket not closed by `data_end`, availability at bucket close, mixed symbols/feeds/timeframes rejected
- [x] 2.2 Implement `aggregation.py`

## 3. Ingest and partitions (TDD)

- [x] 3.1 Write failing tests: two days → two partitions, rejected file writes nothing, quarantined rows not stored, round trip of exact values, too many decimals refused before writing, manifest content and hashes
- [x] 3.2 Implement ingest (D2–D5)

## 4. Immutability (TDD)

- [x] 4.1 Write failing tests: re-ingest is unchanged and modifies nothing (mtimes and bytes), conflicting data refused with no partition modified, byte-identical Parquet for identical input
- [x] 4.2 Implement the two-phase write (D4)

## 5. Loading (TDD)

- [x] 5.1 Write failing tests: loaded bars equal imported, stable fingerprint that changes with data, tampered partition refused, missing trading day reported, store unchanged after loading
- [x] 5.2 Implement `load_bars` (D6)

## 6. CLI and Makefile

- [x] 6.1 Write failing tests for CLI exit codes (0 new/unchanged, 1 refused)
- [x] 6.2 Implement `store_cli.py` and `make store-bars`; ingest `data/canonical/csbr-2026-12-18` into `data/store` and load it back

## 7. Review existing tests (MANDATORY)

- [x] 7.1 Every spec scenario maps to a test; no network; earlier tests pass

## 8. Quality verification and report (MANDATORY - AGENT MUST EXECUTE)

- [x] 8.1 `make check`
- [x] 8.2 Reproducibility: ingest the CSBR file into two fresh stores and compare Parquet and manifest hashes; re-ingest into the same store → unchanged
- [x] 8.3 Write `openspec/changes/historical-store/reports/YYYY-MM-DD-quality-verification.md` and check it is tracked (`git ls-files` after add)

## 9. Documentation (MANDATORY)

- [x] 9.1 Document the store layout, manifest and `make store-bars` in `docs/data-and-execution.md` and the README
- [x] 9.2 Update `docs/status.md` and `docs/backlog/01-phase.md`
