## 0. Setup (MANDATORY - FIRST STEP)

- [x] 0.1 Create branch `feature/alpaca-historical-bars` from `main` and verify that it is the current branch

## 1. Test fixtures

- [x] 1.1 Add `tests/fixtures/alpaca.py`: build raw page JSON from bar tuples, and `ScriptedTransport` that returns scripted responses and records requests

## 2. Credentials and requests (TDD)

- [x] 2.1 Write failing tests: credentials from environment, missing variable named without values, `repr` hides values, first request carries every explicit parameter, invalid symbol and `start >= end` refused without a request
- [x] 2.2 Implement `client.py` (D2, D3; `UrllibTransport` without tests that touch the network)

## 3. Pagination, errors and raw storage (TDD)

- [x] 3.1 Write failing tests: three pages, repeated token, 403, 401 on page 2 keeps page 1 as incomplete, 429 with reset, persistent 500, malformed body, existing output directory refused, manifest hashes, secret sentinels absent from files and errors
- [x] 3.2 Implement `download.py` (D4, D5)

## 4. Conversion (TDD)

- [x] 4.1 Write failing tests: exact prices, tiny price without exponent, non-integer volume fails, incomplete manifest refused, tampered page refused, sorted output, repeat conversion byte-identical, report with gap written next to CSV
- [x] 4.2 Implement `convert.py` (D6)

## 5. CLI, compose and Makefile

- [x] 5.1 Write failing tests for `convert` exit codes (0/2/1) and for `fetch` refusing to run without credentials (no request)
- [x] 5.2 Implement `__main__.py`, the `fetch` compose service with `env_file: .env`, and the `fetch-bars` / `convert-bars` Makefile targets

## 6. Review existing tests (MANDATORY)

- [x] 6.1 Check every spec scenario maps to a test, no test reaches the network, and the earlier tests still pass

## 7. Quality verification and report (MANDATORY - AGENT MUST EXECUTE)

- [x] 7.1 Run `make check` (offline container)
- [x] 7.2 Reproducibility: convert the same recorded raw fixture twice through the CLI and compare CSV hashes
- [ ] 7.3 First real download — ONLY with the user's `.env` in place and explicit approval of symbol/date: `make fetch-bars` then `make convert-bars`; record command, manifest status, counts and coverage (never credentials)
- [x] 7.4 Write `openspec/changes/alpaca-historical-bars/reports/YYYY-MM-DD-quality-verification.md`

## 8. Documentation (MANDATORY)

- [x] 8.1 Document `fetch-bars` / `convert-bars` in the README and the Alpaca section of `docs/data-and-execution.md` (verified facts, `asof=-`, raw layout)
- [x] 8.2 Update `docs/status.md` and `docs/backlog/01-phase.md`
