# watchlist Specification

## Purpose
Record the research universe point-in-time: which symbol-days were selected, when and by which source, rejecting hindsight selections and future attributes, so runs can use a universe fixed before seeing results.
## Requirements
### Requirement: Watchlist file format
A watchlist SHALL be a UTF-8 CSV with the exact header `trading_day,symbol,selected_at_utc,source,float_shares,float_as_of,float_source,note`:
- `trading_day`: `YYYY-MM-DD`, a trading day of `market-calendar`;
- `symbol`: matches the `MarketBar` symbol rule;
- `selected_at_utc`: ISO 8601 with an explicit UTC designator;
- `source`: non-empty, for example `manual-scanner`;
- `float_shares`, `float_as_of`, `float_source`: all empty, or a positive integer, a `YYYY-MM-DD` date and a non-empty source;
- `note`: free text, may be empty.

#### Scenario: Valid watchlist
- **WHEN** a file with two valid rows is loaded
- **THEN** two entries are returned with their fields parsed

#### Scenario: Unknown float
- **WHEN** a row leaves the three float fields empty
- **THEN** the entry's float is unknown (`None`) and nothing is estimated

### Requirement: Invalid watchlists are rejected as a whole
The loader SHALL reject the file with a `WatchlistError` listing every problem with its line number, and SHALL return no entries, when any row:
- has a wrong column count, an invalid symbol, a malformed date or timestamp, or an empty source;
- has a `trading_day` that is not a trading day;
- has `selected_at_utc` at or after the end of that day's extended session (20:00 New York), because the selection would be made in hindsight;
- has a `float_as_of` after the `trading_day`, because the float was not known yet;
- has only some of the float fields, or a non-positive `float_shares`;
- repeats a `trading_day` and `symbol` already present.

A wrong header, invalid UTF-8 or an empty file SHALL also be rejected.

#### Scenario: Hindsight selection
- **WHEN** a row for 2026-12-18 has `selected_at_utc` 2026-12-19T15:00:00Z
- **THEN** the file is rejected naming that line and the hindsight reason

#### Scenario: Float from the future
- **WHEN** a row for 2026-12-18 has `float_as_of` 2026-12-20
- **THEN** the file is rejected naming that line

#### Scenario: Several problems
- **WHEN** line 2 has an invalid symbol and line 4 is a weekend day
- **THEN** one error lists both lines

### Requirement: Eligibility is point-in-time
`Watchlist.symbols_for(day)` SHALL return the symbols of that trading day, sorted. `Watchlist.is_eligible(symbol, instant)` SHALL be true only when an entry exists for that symbol on the trading day of `instant` (New York date) and `instant` is not before its `selected_at`. Non-UTC instants SHALL be rejected.

#### Scenario: Before selection
- **WHEN** a symbol was selected at 14:45 UTC and eligibility is asked at 14:30 UTC the same day
- **THEN** it is not eligible

#### Scenario: After selection
- **WHEN** eligibility is asked at 15:00 UTC that day
- **THEN** it is eligible

#### Scenario: Other day
- **WHEN** eligibility is asked on the next trading day
- **THEN** it is not eligible

### Requirement: The watchlist is identified by its hash
A loaded watchlist SHALL expose the SHA-256 of the file bytes and its file name, so a run can record exactly which universe it used.

#### Scenario: Hash
- **WHEN** a watchlist is loaded
- **THEN** its `sha256` equals the SHA-256 of the file's bytes

### Requirement: Command-line check
`python -m trading_bot_lab.market_data.watchlist_cli <file>` SHALL print the number of entries, trading days, symbols, entries with known float and the SHA-256, and exit 0; on a rejected file it SHALL print every problem and exit 1.

#### Scenario: Rejected file
- **WHEN** the file has a hindsight selection
- **THEN** the command prints the problem with its line and exits 1

