# bar-csv-import Specification

## Purpose
Import the lab's provider-independent canonical bar CSV (`bar-csv/1`) into `MarketBar` values: whole-file rejection, per-row quarantine without repair, duplicate policy, trading-session check and deterministic output (ADR-010).
## Requirements
### Requirement: Canonical bar CSV v1 format
The lab SHALL define one canonical CSV format for bars:
- UTF-8 encoding, comma-separated, with a header row exactly `symbol,timeframe,open_at_utc,open,high,low,close,volume,feed`.
- `open_at_utc` is ISO 8601 with an explicit UTC designator (`Z` or `+00:00`).
- Prices are plain decimal strings; `volume` is an integer string.
- `timeframe` is `1m` or `5m`, and every row of one file uses the same timeframe.

The importer SHALL reject the whole file with a `BarFileError` when:
- the header differs (missing, extra or reordered columns);
- the file is not valid UTF-8;
- the file has no data rows;
- rows mix timeframes.

#### Scenario: Valid file
- **WHEN** a file with the exact header and valid 1m rows is imported
- **THEN** every row becomes a `MarketBar`, and none is quarantined

#### Scenario: Wrong header
- **WHEN** the header has columns in another order or a missing `feed` column
- **THEN** `BarFileError` is raised naming the expected header, and no bars are returned

#### Scenario: Mixed timeframes
- **WHEN** a file contains both `1m` and `5m` rows
- **THEN** `BarFileError` is raised

#### Scenario: Empty file
- **WHEN** a file contains only the header
- **THEN** `BarFileError` is raised

### Requirement: Invalid rows are quarantined, never repaired
Each data row SHALL be parsed into a `MarketBar`, with `close_at = open_at + timeframe` and `available_at = close_at + availability_delay`, where the delay is an import parameter that defaults to zero and is recorded in the report. A row that cannot be parsed, or that violates a `MarketBar` invariant, SHALL be quarantined with its 1-based line number, its raw content and a reason. The importer SHALL NOT round, fill, clamp or otherwise correct values.

#### Scenario: Non-numeric price
- **WHEN** a row has `high` = `abc`
- **THEN** that row is quarantined with a reason naming `high`, and the other rows are imported

#### Scenario: Timestamp without UTC designator
- **WHEN** a row has `open_at_utc` = `2026-03-06T14:30:00` (no zone)
- **THEN** the row is quarantined

#### Scenario: Fractional volume
- **WHEN** a row has `volume` = `1500.5`
- **THEN** the row is quarantined

#### Scenario: Invariant violation
- **WHEN** a row has `high` lower than `close`
- **THEN** the row is quarantined with the `InvalidBarError` message as its reason

#### Scenario: Availability delay
- **WHEN** a file is imported with an availability delay of 2 seconds
- **THEN** each bar's `available_at` is its `close_at` plus 2 seconds

### Requirement: Duplicates are detected
Two rows with the same `symbol`, `timeframe` and `open_at_utc` SHALL be treated as duplicates.
- **Exact duplicates** (same values): the first row SHALL be kept and the later ones quarantined as `duplicate`.
- **Conflicting duplicates** (different values): every row with that key SHALL be quarantined as `conflicting duplicate`, because the lab cannot know which one is right.

#### Scenario: Exact duplicate
- **WHEN** the same row appears twice
- **THEN** one bar is imported and the second row is quarantined as `duplicate`

#### Scenario: Conflicting duplicate
- **WHEN** two rows share symbol, timeframe and `open_at_utc` but have different `close`
- **THEN** both rows are quarantined as `conflicting duplicate`, and no bar for that minute is imported

### Requirement: Bars must fall inside a trading day's extended window
A bar SHALL be quarantined when its `open_at` is not in the `PREMARKET`, `REGULAR` or `AFTER_HOURS` session of `market-calendar`. This includes weekends, holidays, overnight hours and dates outside the calendar coverage.

#### Scenario: Holiday bar
- **WHEN** a row has `open_at_utc` on 2026-12-25 at 15:00 UTC
- **THEN** the row is quarantined with reason `outside trading session`

#### Scenario: Out of calendar coverage
- **WHEN** a row is dated 2017-06-01
- **THEN** the row is quarantined with a reason naming the calendar coverage

### Requirement: Import result is deterministic
The importer SHALL return the valid bars sorted by `(symbol, open_at)` regardless of the input order. Importing the same file twice with the same parameters SHALL produce identical results and reports. The report SHALL NOT contain wall-clock time.

#### Scenario: Unordered input
- **WHEN** rows are in reverse chronological order
- **THEN** the bars are returned in ascending order and the report counts the out-of-order rows

#### Scenario: Repeat import
- **WHEN** the same file is imported twice
- **THEN** both results compare equal and their serialised reports are byte-identical

