## 0. Setup (MANDATORY - FIRST STEP)

- [x] 0.1 Create branch `feature/strategy-lab` from `main` and verify that it is the current branch

## 1. Data (needs the user's approval: network)

- [x] 1.1 Download 2–3 full days of active small caps chosen by the user (`make fetch-bars`, `make convert-bars`, `make store-bars`); record coverage per day

## 2. Shared input loading (TDD)

- [x] 2.1 Write a failing test that the CLI and a lab run of the same symbol-day give the same fills and trades; move config, calendar and bar loading into a helper used by both

## 3. Lab logic (TDD)

- [x] 3.1 Write failing tests for `available_days` (bar counts, incomplete warning) and implement
- [x] 3.2 Write failing tests for `LabParameters` and `apply` (valid overrides, invalid window rejected) and implement
- [x] 3.3 Write failing tests for `run_lab` (not-certified reason, parameters in the manifest) and the conversion to chart records; implement
- [x] 3.4 Write failing tests for `parameter_differences` and for saving (folder, run id, no overwrite); implement

## 4. Page and service (TDD)

- [x] 4.1 Write failing `AppTest` tests (Laboratorio page: banner, choose day, run, invalid parameters, compare, save); implement the page
- [x] 4.2 List `reports/lab/` in the runs page; mount `reports/lab` read-write in `ui`; open it locally and check with a real day

## 5. Review existing tests (MANDATORY)

- [x] 5.1 Every scenario maps to a test; no network in tests; earlier tests pass

## 6. Quality verification and report (MANDATORY - AGENT MUST EXECUTE)

- [x] 6.1 `make check`
- [x] 6.2 Write `openspec/changes/strategy-lab/reports/YYYY-MM-DD-quality-verification.md` and confirm it is tracked (`git ls-files`)

## 7. Documentation (MANDATORY)

- [x] 7.1 ADR-012; `docs/roadmap.md`, `docs/architecture.md`, `docs/data-and-execution.md`, `docs/security.md`, `docs/status.md`, the status artifact
