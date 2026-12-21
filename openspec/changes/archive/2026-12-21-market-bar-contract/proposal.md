## Why

Roadmap phase 1, first change (backlog T1.1). Every later piece (CSV import, Parquet store, strategies, backtest, replay) consumes market bars. Without one strict bar contract and a reliable US market calendar, lookahead, timezone and DST mistakes slip in silently, and they are the most common way a backtest lies. This has to exist before any data is imported.

## What Changes

- New pure domain model `MarketBar`. It has a symbol, a timeframe (1m or 5m), timestamps for when the bar opened, closed and became available (`open_at`, `close_at`, `available_at`, all UTC), OHLC prices as `Decimal`, volume as an integer share count, and its data source (`feed`). It enforces its invariants on construction and fails closed on any violation.
- An explicit availability rule: `MarketBar.is_available_at(t)` is true only once `available_at <= t`. This is the single lookahead guard every consumer must use.
- `Timeframe` enum (`1m`, `5m`) with its duration and alignment rule.
- `UsEquityCalendar`: classifies a UTC instant into a market session (`PREMARKET`, `REGULAR`, `AFTER_HOURS`, `CLOSED`) using the NYSE calendar. It accounts for daylight saving time, holidays and early closes, and refuses dates the calendar does not cover.
- A synthetic bar builder for tests. Its bars are always labelled with feed `SYNTHETIC`, so they can never be mistaken for real data.
- Out of scope: CSV parsing, quarantine, coverage reports (`csv-import-validation`); Parquet, the 5m aggregation pipeline and manifests (`historical-store`); quotes, halts and corporate actions.

## Capabilities

### New Capabilities
- `market-bar`: the bar contract, its invariants, the timeframe rules and the availability (no-lookahead) rule.
- `market-calendar`: US equity session classification in UTC, with DST, holidays, early closes and limits on the calendar's coverage.

### Modified Capabilities
_None._

## Impact

- New code: `src/trading_bot_lab/domain/market_bar.py`, `src/trading_bot_lab/market_data/calendar.py`, `tests/fixtures/bars.py`.
- New runtime dependencies (need user approval, installed only in the container): `exchange-calendars` (NYSE sessions, holidays and early closes; it brings in pandas and numpy, which the stack already plans to use) and `tzdata` (a pinned IANA time zone database, so DST rules do not depend on the image's OS).
- No changes to configuration files, the network or brokers.
