# alpaca-bar-conversion Specification

## Purpose
Convert a complete, hash-verified raw Alpaca download into canonical `bar-csv/1` with exact decimals and feed `SIP`, deterministically, and validate it with the bar importer.
## Requirements
### Requirement: Only complete downloads are converted
The converter SHALL read a raw download directory, check that `manifest.json` says `complete` and that every listed page exists with the recorded SHA-256, and SHALL refuse the conversion otherwise.

#### Scenario: Incomplete download
- **WHEN** the manifest says `incomplete`
- **THEN** conversion is refused and no CSV is written

#### Scenario: Tampered page
- **WHEN** a page's bytes no longer match its recorded hash
- **THEN** conversion is refused

### Requirement: Bars map exactly to canonical CSV
Each Alpaca bar SHALL become one `bar-csv/1` row:
- `symbol` from the `bars` key, `timeframe` from the manifest (`1Min` → `1m`, `5Min` → `5m`);
- `open_at_utc` from `t` (the bar start), normalised to `YYYY-MM-DDTHH:MM:SS+00:00`;
- `open`, `high`, `low`, `close` from `o`, `h`, `l`, `c`, parsed from the JSON text as Decimal and written in plain decimal notation (no exponent), never through float;
- `volume` from `v`, which SHALL be an integer;
- `feed` = `SIP`.

`n` and `vw` SHALL NOT be written (not part of `bar-csv/1`); they stay in the raw pages.

A bar whose fields cannot be represented in `bar-csv/1` (missing field, non-numeric price, non-integer volume, unparseable `t`) SHALL fail the conversion naming the page and the bar index, so the problem is visible instead of silently dropped. A representable bar that breaks a market rule (for example `h` below `c`) SHALL be written unchanged, so the importer quarantines it with its reason.

#### Scenario: Exact prices
- **WHEN** a raw bar has `"o": 2.1, "h": 2.25, "l": 2.05, "c": 2.2`
- **THEN** the row has `2.1,2.25,2.05,2.2`, identical to the JSON text

#### Scenario: Tiny price without exponent
- **WHEN** a raw bar has `"l": 1e-05`
- **THEN** the row has `0.00001`

#### Scenario: Non-integer volume
- **WHEN** a raw bar has `"v": 100.5`
- **THEN** the conversion fails naming the page and bar

### Requirement: Conversion is deterministic and validated
Rows SHALL be written sorted by `(symbol, open_at_utc)`. Converting the same raw directory twice SHALL produce byte-identical CSV files. The written file SHALL then be imported with `import_bar_csv`, and the command SHALL write its `report.json` and `quarantine.csv` next to the CSV, with the same exit codes as the import CLI (0 clean, 2 quarantined, 1 rejected).

#### Scenario: Repeat conversion
- **WHEN** the same raw directory is converted twice
- **THEN** the two CSV files have the same SHA-256

#### Scenario: Validation report produced
- **WHEN** a converted file has a regular-session gap
- **THEN** the report written next to it lists the gap

