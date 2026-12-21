## Why

Roadmap phase 1, backlog T1.2. The lab can represent a valid bar (`market-bar`) but cannot ingest any. Real data will come first from Alpaca (ADR-010) and later possibly from DAS or TradingView. If each source is validated differently, gaps, duplicates and time-zone errors get through silently. The lab needs one provider-independent file format and one importer that validates it, quarantines bad rows and reports coverage, before any real data is downloaded.

## What Changes

- A **canonical bar CSV v1** owned by the lab: `symbol,timeframe,open_at_utc,open,high,low,close,volume,feed`, one timeframe per file, timestamps in UTC ISO 8601. Every source writes this format; the importer reads only this format.
- `import_bar_csv(path, availability_delay)` returns an `ImportResult`:
  - The valid bars, as `MarketBar`, in deterministic order.
  - The quarantined rows, each with its line number and reason.
  - A coverage report.

  A malformed file (header or encoding) is rejected as a whole; a bad row is quarantined, never repaired.
- Row checks:
  - Numeric parsing to `Decimal` and `int`, and every `MarketBar` invariant.
  - Exact and conflicting duplicates.
  - Bars outside a trading day's 04:00–20:00 ET window, using `market-calendar`.
- Coverage report per symbol and trading day:
  - Bar counts by session.
  - Regular-session coverage and its missing minutes (gaps). A gap is reported, never filled, and is not interpreted as a halt.
  - The SHA-256 of the file and the counts of rows read and quarantined.
- `write_import_report(result, out_dir)` writes `report.json` and `quarantine.csv`. `make import-csv FILE=... OUT=...` runs the importer in the offline container.
- Out of scope: downloading from Alpaca (`alpaca-historical-bars`); Parquet, the manifest and 5m aggregation (`historical-store`); converters for DAS or TradingView exports.

## Capabilities

### New Capabilities
- `bar-csv-import`: the canonical CSV v1 format, file- and row-level validation, quarantine and the deterministic import result.
- `data-coverage-report`: per symbol and day session counts, regular-session coverage and gaps, file hash, and the persisted report and quarantine files.

### Modified Capabilities
_None._

## Impact

- New code: `src/trading_bot_lab/market_data/csv_import.py`, `src/trading_bot_lab/market_data/coverage.py`, `src/trading_bot_lab/market_data/__main__.py` (CLI), plus tests and synthetic CSV fixtures under `tests/fixtures/csv/`.
- `Makefile`: new `import-csv` target (service `test`, no network).
- No new dependencies: the standard library `csv`, `hashlib`, `json` and `decimal` are enough.
- No network, no credentials, no change to existing specs.
