# market-bar Specification

## Purpose
Define the immutable OHLCV bar used across data, backtest and replay: valid by construction, UTC timestamps, exact prices and a single availability rule that prevents lookahead.

## Requirements
### Requirement: A market bar is valid by construction
`MarketBar` SHALL be an immutable value with `symbol`, `timeframe`, `open_at`, `close_at`, `available_at`, `open`, `high`, `low`, `close`, `volume` and `feed`. Creating a bar that violates any invariant SHALL raise `InvalidBarError` naming the violated rule. No invalid bar can exist, and no value is corrected silently.

The invariants are:
- `symbol` is non-empty and upper case (letters, digits, `.` or `-`); `feed` is non-empty.
- Prices are `Decimal` and greater than 0. `low <= min(open, close)`, `high >= max(open, close)` and `low <= high`.
- `volume` is an `int` and at least 0.
- `open_at`, `close_at` and `available_at` are timezone-aware and in UTC.

#### Scenario: Valid bar
- **WHEN** a 1m bar is created for `ABCD` with `open_at` 2026-03-06 14:30:00 UTC, `close_at` 14:31:00 UTC, `available_at` 14:31:00 UTC, prices O 2.10 H 2.25 L 2.05 C 2.20 and volume 15000
- **THEN** the bar is created and its fields keep exactly those values

#### Scenario: Naive timestamp
- **WHEN** any timestamp has no timezone
- **THEN** `InvalidBarError` is raised

#### Scenario: Non-UTC timestamp
- **WHEN** `open_at` is timezone-aware but in America/New_York
- **THEN** `InvalidBarError` is raised; converting to UTC is the importer's job, not the bar's

#### Scenario: Inconsistent OHLC
- **WHEN** `high` is lower than `close`, or `low` is higher than `open`
- **THEN** `InvalidBarError` is raised

#### Scenario: Non-positive price or negative volume
- **WHEN** a price is 0 or negative, or `volume` is negative
- **THEN** `InvalidBarError` is raised

#### Scenario: Float price
- **WHEN** a price is passed as a `float`
- **THEN** `InvalidBarError` is raised

### Requirement: Bar timestamps match the timeframe
The timeframe SHALL be `1m` or `5m`. `close_at` SHALL equal `open_at` plus the timeframe duration. `open_at` SHALL be aligned to the timeframe: whole minutes for `1m`, minutes divisible by 5 for `5m`, with zero seconds and microseconds. `available_at` SHALL NOT be earlier than `close_at`.

#### Scenario: Wrong duration
- **WHEN** a `1m` bar has `close_at` two minutes after `open_at`
- **THEN** `InvalidBarError` is raised

#### Scenario: Misaligned 5m bar
- **WHEN** a `5m` bar has `open_at` at 14:32:00 UTC
- **THEN** `InvalidBarError` is raised

#### Scenario: Available before closing
- **WHEN** `available_at` is earlier than `close_at`
- **THEN** `InvalidBarError` is raised

#### Scenario: Late availability is allowed
- **WHEN** `available_at` is 3 seconds after `close_at` (feed delay)
- **THEN** the bar is valid and keeps that `available_at`

### Requirement: A bar is only visible once available
`MarketBar.is_available_at(as_of)` SHALL return true only when `available_at <= as_of`. `as_of` SHALL be a UTC timezone-aware instant, otherwise `InvalidBarError` is raised. A decision at a given instant SHALL only use bars available at that instant.

#### Scenario: Decision before the bar closes
- **WHEN** a bar closing at 14:31:00 UTC with `available_at` 14:31:00 UTC is checked at 14:30:59 UTC
- **THEN** `is_available_at` returns false

#### Scenario: Decision at availability
- **WHEN** the same bar is checked at 14:31:00 UTC
- **THEN** `is_available_at` returns true

#### Scenario: Naive decision time
- **WHEN** `is_available_at` receives a naive datetime
- **THEN** `InvalidBarError` is raised

### Requirement: Synthetic test bars are labelled
The test bar builder SHALL produce valid `MarketBar` instances with `feed` set to `SYNTHETIC`, and SHALL NOT allow another feed. This keeps synthetic data from being mistaken for real market data in tests or reports.

#### Scenario: Builder default
- **WHEN** a test builds a bar with the builder and default values
- **THEN** the bar is valid and its feed is `SYNTHETIC`

