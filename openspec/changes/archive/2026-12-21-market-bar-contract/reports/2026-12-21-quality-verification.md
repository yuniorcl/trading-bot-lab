# Quality verification — market-bar-contract
- Date: 2026-12-21
- Branch: feature/market-bar-contract
- Runtime: podman, image `localhost/trading-bot-lab:dev` (Python 3.12.16, uv 0.14.0). Nothing installed on the host.

## Dependencies added (user-approved, container only)
- `exchange-calendars` 4.13.4, `tzdata` 2026.6; transitive: pandas 3.1.2, numpy 2.5.5, python-dateutil 4.0.0, toolz 1.2.0, pyluach 2.3.0, korean-lunar-calendar 0.4.0.
- `exchange_calendars` ships no type information: mypy override `ignore_missing_imports` limited to that module; its values are converted to typed `datetime` at the boundary (`_to_utc_datetime`).

## Library spike (design D4 risk), offline container
- XNYS coverage with start 2018-01-01: 2018-01-02 .. 2027-12-21.
- 2026-03-06 open/close 14:30/21:00 UTC; 2026-11-27 and 2026-12-24 early close 18:00 UTC; 2026-12-25 not a session.
- Out of range raises `DateOutOfBounds` (a ValueError) → wrapped as `CalendarError` by our own bounds check.
- Conclusion: the library satisfies the spec; D4 stands.

## Commands executed
- `make check` (service `test`, `network_mode: none`) → exit 0
  - `ruff check src tests` → All checks passed
  - `ruff format --check src tests` → 25 files already formatted
  - `mypy src tests` (strict) → Success: no issues found in 25 source files
  - `pytest` → 72 passed in 0.96s (25 from phase 0 + 47 new)

## TDD evidence (red → green)
| Block | Red (observed) | Green |
|---|---|---|
| Calendar spike (DST, holiday, early close) | ModuleNotFoundError `trading_bot_lab.market_data` | 32 passed |
| Calendar boundaries and failure modes | none: green on first run, because naive and coverage checks were implemented in 2.2 | 44 passed |
| MarketBar invariants and timeframe | ImportError `market_bar` | 66 passed |
| `is_available_at` | 4 failed (AttributeError) | 70 passed |
| Synthetic builder | ImportError `tests.fixtures.bars` | 72 passed |

The boundary block did not show red. Its tests are still meaningful (reasoned, not run as a mutation test):
- Without the naive check, `astimezone` would assume local time and not raise.
- Without our coverage check, the library would raise `DateOutOfBounds` instead of `CalendarError`.
Either way the corresponding tests would fail.

## Spec coverage
All 23 scenarios of `specs/market-bar` and `specs/market-calendar` map to tests in `tests/unit/domain/test_market_bar.py`, `tests/unit/market_data/test_calendar.py` and `tests/unit/test_synthetic_bars.py`. No mocks are used; the calendar tests run against the real XNYS data.

## Notes
- The bar tests keep a local `_bar(**overrides)` helper instead of the synthetic builder, because they need invalid types and a custom feed, which the builder deliberately forbids.
- Calendar coverage ends 2027-12-21 (library default). Backtests after that date fail closed until the library is updated.

## Verify findings (`/opsx:verify`)
- WARNING fixed: a text timeframe (`"1m"`) raised `AttributeError` instead of `InvalidBarError`. Test `test_should_reject_bar_when_timeframe_is_not_a_timeframe` added (red: 3 failed), `isinstance(Timeframe)` check added (green). `make check` re-run: ruff OK, mypy OK, 75 passed.
- Design D1 wording aligned with the implementation (`InvalidBarError` with a message, not a `rule` argument).

## Outcome
- PASS — blocking issues: none
