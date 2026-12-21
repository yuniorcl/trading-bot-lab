# data-coverage-report Specification

## Purpose
Make data quality visible before any backtest: per symbol and New York trading day coverage, regular-session gaps (never filled, never a halt), input identification by SHA-256, and the report/quarantine files and CLI exit codes.
## Requirements
### Requirement: Coverage is reported per symbol and trading day
The coverage report SHALL contain one entry per symbol and New York trading day present among the valid bars, with:
- the first and last bar `open_at`;
- the bar count per session (`PREMARKET`, `REGULAR`, `AFTER_HOURS`);
- the number of expected regular-session bars (from `market-calendar`, early closes included) and the number present;
- the missing regular-session intervals (gaps), as `[start, end)` UTC ranges merged across consecutive missing bars.

Premarket and after-hours gaps SHALL NOT be listed, because sparse extended-hours trading is normal for small caps; only their counts are reported.

#### Scenario: Complete regular session
- **WHEN** a symbol has every 1m bar from 09:30 to 16:00 ET on a normal day
- **THEN** expected and present are both 390, and there are no gaps

#### Scenario: Gap in regular session
- **WHEN** the 10:00 and 10:01 ET bars are missing on that day
- **THEN** the day has exactly one gap from 10:00 to 10:02 ET (as UTC), and present is 388

#### Scenario: Early close
- **WHEN** the day is 2026-11-27 (early close at 13:00 ET) with all bars present
- **THEN** expected regular bars are 210

#### Scenario: Premarket only
- **WHEN** a symbol has only premarket bars on a day
- **THEN** the entry shows those premarket bars, 0 regular bars present and the whole regular session as one gap

### Requirement: A gap is not a halt
The report SHALL describe gaps as missing bars only. It SHALL NOT label them as halts, and the importer SHALL NOT create bars for them.

#### Scenario: Gap stays missing
- **WHEN** a regular-session minute has no row
- **THEN** no bar exists for that minute in the result, and the report lists it as a gap

### Requirement: The report identifies its input
The report SHALL include:
- the input file name and the SHA-256 of its bytes;
- the canonical format version, the timeframe and the availability delay;
- the counts of rows read, bars imported, rows quarantined and out-of-order rows;
- the feeds seen.

#### Scenario: File hash
- **WHEN** a file is imported
- **THEN** the report's `sha256` equals the SHA-256 of the file's bytes

#### Scenario: Feed recorded
- **WHEN** all rows have feed `IEX`
- **THEN** the report lists feeds `["IEX"]`

### Requirement: Report and quarantine are written to disk
`write_import_report(result, out_dir)` SHALL write two files into `out_dir`, refusing to overwrite existing ones:
- `report.json`: UTF-8, sorted keys, Decimal and datetime values as strings;
- `quarantine.csv`: columns `line,reason,raw`.

A command-line entry point SHALL import a file and write these outputs. Its exit status SHALL be 0 when nothing is quarantined, 2 when rows were quarantined, and 1 when the file is rejected.

#### Scenario: Write outputs
- **WHEN** an import with one quarantined row is written to an empty directory
- **THEN** `report.json` and `quarantine.csv` exist, and `quarantine.csv` has a header and one row

#### Scenario: Refuse to overwrite
- **WHEN** `report.json` already exists in `out_dir`
- **THEN** writing fails and the existing file is unchanged

#### Scenario: CLI exit status
- **WHEN** the CLI imports a file in which some rows are quarantined
- **THEN** it writes both files and exits with status 2

