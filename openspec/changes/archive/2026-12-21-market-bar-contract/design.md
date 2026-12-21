## Context

Phase 1, first change. Phase 0 left a validated configuration and a containerised toolchain; there is still no market data model. `docs/data-and-execution.md` and `docs/architecture.md` fix the rules:
- `MarketBar(symbol, open_at, close_at, available_at, OHLCV, feed)`.
- Decimal prices and integer share quantities; UTC internally and America/New_York for the US calendar.
- DST and holidays must be tested.
- No lookahead, and only complete bars may be used.

## Goals / Non-Goals

**Goals:**
- One immutable bar type that cannot hold an invalid bar.
- A single, explicit no-lookahead rule (`is_available_at`).
- A correct US session calendar in UTC with DST, holidays and early closes, verified against real dates.
- A synthetic bar builder for every later test, always labelled.

**Non-Goals:**
- Parsing CSV, normalising source time zones or quarantining rows (next change).
- Aggregating 1m into 5m (`historical-store`).
- Halts, quotes, corporate actions and the point-in-time universe.
- Using the calendar in configuration validation (for example checking `session.*` windows against exchange hours).

## Decisions

### D1. `MarketBar` is a frozen dataclass in the domain, validated in `__post_init__`
`@dataclass(frozen=True, slots=True)` in `domain/market_bar.py`, with no Pydantic. The domain stays framework-free (CLAUDE.md), and construction is the only path, so the invariants hold everywhere. Validation raises `InvalidBarError` with a message naming the violated rule and never coerces values: a naive or non-UTC datetime, a float price, a text timeframe or a negative volume is an upstream bug that must surface. Runtime `isinstance` checks guard `Timeframe`, `Decimal` and `int`, because mypy cannot see what the importer builds from text.
- *Alternative:* a Pydantic model. Rejected: it coerces by default, its validation cost on millions of bars needs justifying, and it puts a framework in the domain.

### D2. Three timestamps, availability is explicit
`open_at` and `close_at` describe the interval, and `available_at` is when the lab could have known the bar. The importer fills `available_at` (by default `close_at`, plus any feed delay declared for the source). `is_available_at(as_of)` is the only visibility predicate; strategies, the backtester and replay will all use it. There is no "current bar" shortcut.
- *Alternative:* a single `timestamp` field. Rejected: it is ambiguous (does it mark the open or the close?), and that ambiguity is the classic source of lookahead.

### D3. `Timeframe` is a StrEnum with duration and alignment
`Timeframe.ONE_MINUTE = "1m"` and `Timeframe.FIVE_MINUTES = "5m"`, each with a `duration` property. Alignment is checked on UTC minutes. Because the America/New_York offset is a whole number of hours, UTC alignment equals ET alignment for 1m and 5m, so no time-zone conversion is needed inside the bar.

### D4. The calendar uses `exchange-calendars` (XNYS) behind a small lab class
`market_data/calendar.py` defines `UsEquityCalendar`, which wraps `exchange_calendars.get_calendar("XNYS")`. It exposes only `session_at(instant) -> MarketSession` and `regular_hours(day) -> RegularHours | None`, and it converts pandas timestamps to `datetime` at the boundary, so pandas never leaks out. The extended-hours bounds (04:00 and 20:00 ET) are module constants computed with `zoneinfo` for each date, so DST is handled by the time zone database rather than by hand.

`exchange-calendars` is maintained, covers NYSE holidays, special closes and ad-hoc closures (for example national days of mourning), and is widely used in quantitative tooling. Its weight is pandas and numpy, which the roadmap already plans for Parquet and analysis.
- *Alternative A:* our own YAML of holidays and early closes. No dependency, but we would maintain exchange rules by hand, with a real risk of silent mistakes (unscheduled closures, Juneteenth since 2022).
- *Alternative B:* `pandas_market_calendars`. Similar data, built on top of `exchange-calendars`; it adds a layer without benefit for us.

There is no port or Protocol yet: the class is the only implementation and has no domain consumer. A port is introduced when the engine needs to swap it (YAGNI, CLAUDE.md).

### D5. `tzdata` as an explicit dependency
`zoneinfo` reads the operating system's tz database. Pinning `tzdata` in `uv.lock` makes DST rules part of the locked, reproducible environment rather than of the base image.

### D6. Coverage fails closed
The calendar is created with explicit bounds, from `CALENDAR_START = 2018-01-01` to the default end of `exchange-calendars`. An instant outside those bounds raises `CalendarError` naming the covered range. The start date is a deliberate choice: small-cap research data before 2018 is not planned, and a narrower range loads faster. Extending it is a one-line change.

### D7. Synthetic builder in `tests/fixtures/bars.py`
`synthetic_bar(symbol="TEST", timeframe=ONE_MINUTE, open_at=..., open=..., ...)` takes keyword overrides for any field except `feed`, which is fixed to `SYNTHETIC`. Tests state only the fields that matter to them; the builder derives `close_at` and `available_at` unless the test overrides them.

### Package layout
```
src/trading_bot_lab/domain/market_bar.py     # MarketBar, Timeframe, InvalidBarError
src/trading_bot_lab/market_data/__init__.py
src/trading_bot_lab/market_data/calendar.py  # UsEquityCalendar, MarketSession, RegularHours, CalendarError
tests/fixtures/__init__.py
tests/fixtures/bars.py                       # synthetic_bar()
tests/unit/domain/test_market_bar.py
tests/unit/market_data/test_calendar.py
```

## Risks / Trade-offs

- [`exchange-calendars` is a heavier dependency: pandas and numpy] → It is confined to `market_data/calendar.py` and pandas types never cross that module's boundary. pandas is planned for the stack anyway.
- [Future calendar changes, such as new holidays, need a library update] → Versions are pinned in `uv.lock`; updating is a reviewed change. The tests pin known 2026 dates, so a regression is visible.
- [`exchange-calendars` behaviour or API differs from what the design assumes] → The first implementation task is a test against real 2026 dates; if the library cannot meet the spec, stop and revisit D4 before writing more code.
- [Validating every bar in `__post_init__` costs CPU on large imports] → It is acceptable for 1m small-cap data; measure in `historical-store` before optimising.

## Migration Plan

New code only. Rollback: revert the branch and remove the two dependencies with `uv remove`.

## Open Questions

- None blocking. The data source for real CSV files (TradingView, DAS or a provider export) is decided in `csv-import-validation`.
