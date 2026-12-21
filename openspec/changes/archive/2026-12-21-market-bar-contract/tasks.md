## 0. Setup (MANDATORY - FIRST STEP)

- [x] 0.1 Create branch `feature/market-bar-contract` from `main` and verify that it is the current branch

## 1. Dependencies

- [x] 1.1 After user approval, add `exchange-calendars` and `tzdata` with uv in the container (`make` + `uv add`); confirm the `uv.lock` diff and `make sync`

## 2. Calendar spike against real dates (TDD, design D4 risk)

- [x] 2.1 Write failing tests for the DST start/end, holiday and early-close scenarios in `tests/unit/market_data/test_calendar.py`
- [x] 2.2 Implement `UsEquityCalendar.regular_hours` and `session_at` with `MarketSession`, `RegularHours` and `CalendarError`; stop and report if the library cannot satisfy the spec

## 3. Calendar boundaries and failure modes (TDD)

- [x] 3.1 Write failing tests for window boundaries (03:59:59, 04:00, 16:00, 20:00 ET), the weekend, a naive instant and an out-of-coverage instant
- [x] 3.2 Implement the coverage bounds (design D6) and the naive check

## 4. MarketBar invariants (TDD)

- [x] 4.1 Write failing tests for the valid bar, naive and non-UTC timestamps, inconsistent OHLC, non-positive price, negative volume and float price
- [x] 4.2 Implement `MarketBar`, `Timeframe` and `InvalidBarError` (design D1, D3)
- [x] 4.3 Write failing tests for wrong duration, misaligned 5m bar, available before closing and late availability, then implement them

## 5. Availability rule (TDD)

- [x] 5.1 Write failing tests for `is_available_at` before, at and after availability, and with a naive `as_of`
- [x] 5.2 Implement `is_available_at`

## 6. Synthetic builder (TDD)

- [x] 6.1 Write a failing test checking that the builder default is valid and labelled `SYNTHETIC`, and that `feed` cannot be overridden
- [x] 6.2 Implement `tests/fixtures/bars.py` (design D7) and use it in the bar tests where it reduces noise

## 7. Review existing tests (MANDATORY)

- [x] 7.1 Check that every spec scenario maps to at least one test, that no test only verifies mocks and that the phase-0 tests still pass

## 8. Quality verification and report (MANDATORY - AGENT MUST EXECUTE)

- [x] 8.1 Run `make check` (offline container); confirm the network guard is active
- [x] 8.2 Write `openspec/changes/market-bar-contract/reports/YYYY-MM-DD-quality-verification.md`

## 9. Documentation (MANDATORY)

- [x] 9.1 Update `docs/status.md` and `docs/backlog/01-phase.md` (change state)
