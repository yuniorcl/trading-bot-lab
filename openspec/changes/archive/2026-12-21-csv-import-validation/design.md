## Context

Phase 1. `market-bar` and `market-calendar` exist. ADR-010 makes Alpaca the first real source and requires a provider-independent canonical CSV. `docs/data-and-execution.md` sets the import rules:
- validate OHLC, volume, duplicates, ordering, time zone, gaps and calendar;
- quarantine and report instead of filling silently;
- hash the files;
- never confuse a missing bar with a halt.

## Goals / Non-Goals

**Goals:**
- One canonical file format that every source adapter targets.
- An importer that is total: every row ends up either as a bar or in quarantine with a reason.
- A deterministic, hash-identified coverage report that makes data quality visible before any backtest.

**Non-Goals:**
- Downloading data, Parquet storage, manifests, 5m aggregation.
- Converters for DAS or TradingView.
- Gap analysis outside the regular session; corporate actions; halts.
- Streaming or very large files. Phase-1 files are at most a few days of 1m bars per symbol, so they fit in memory.

## Decisions

### D1. Canonical CSV v1 with an exact header
`symbol,timeframe,open_at_utc,open,high,low,close,volume,feed`. Comparing the header exactly (not "contains these columns") rejects reordered or renamed columns, which are typical of hand-edited or foreign exports. `feed` is per row so mixed-feed files stay honest, but the report summarises the feeds. `close_at` is not a column: the importer derives it from `timeframe`, which avoids a second source of truth. The format version is a constant (`CANONICAL_FORMAT = "bar-csv/1"`) recorded in the report.
- *Alternative:* accept any column order or configurable column mapping profiles. That flexibility belongs in source converters, not in the importer.

### D2. Two error levels: file rejection and row quarantine
- `BarFileError` (raised) covers a wrong header, invalid UTF-8, an empty file or mixed timeframes: the file as a whole cannot be trusted.
- `QuarantinedRow(line, reason, raw)` (collected) covers every per-row failure.

The importer never raises for a single bad row, so one corrupt line does not hide the quality of the rest. It never repairs a value either (fail closed, CLAUDE.md).

### D3. Strict parsing helpers
- Prices: plain decimals only (`[0-9]+(\.[0-9]+)?`), then `Decimal(text)`. `Decimal()` alone accepts `2_10` (= 210), exponents, signs, whitespace, `NaN` and `Infinity`; all of them are quarantined. The `MarketBar` invariants then check positivity.
- Volume: digits only (`str.isdigit()` after stripping), so `1500.5` and `-1` fail.
- Timestamp: `datetime.fromisoformat`, requiring `utcoffset() == 0`, then normalised to `UTC`. A naive timestamp or another offset is quarantined: conversion is the source adapter's job.

### D4. Duplicate policy (exact keeps first, conflicting drops all)
Rows are grouped by `(symbol, timeframe, open_at)` after parsing. If all rows of a group have equal values, the first is kept and the rest quarantined; otherwise all are quarantined. Choosing one of the conflicting rows would invent data.

### D5. Session check through `UsEquityCalendar`
Each parsed bar's `open_at` is classified; `CLOSED` → quarantine `outside trading session`, and `CalendarError` → quarantine with its message. One `UsEquityCalendar` instance is created per import (about 1 s, measured in `market-bar-contract`) and injected as an argument with a default, so tests can share a module-scoped instance.

### D6. Coverage computation (`coverage.py`)
For each `(symbol, trading day in America/New_York)`:
1. Count bars by session.
2. Build the expected regular grid from `regular_hours(day)` with a step equal to the timeframe; for 5m the grid starts at the regular open (09:30 is 5m-aligned).
3. Gaps are the grid instants with no bar, merged into `[start, end)` ranges.

This is pure computation on the imported bars plus the calendar, with no IO. Results are frozen dataclasses (`DayCoverage`, `ImportReport`), so equality and repeat-import tests are straightforward.

### D7. Serialisation and CLI
`write_import_report` serialises with `json.dumps(..., sort_keys=True, indent=2)`, converting Decimal and datetime values to strings through one explicit converter (no `default=str` catch-all that would hide unexpected types). Files are opened with mode `"x"`, so an existing file makes writing fail instead of overwriting it.

The CLI `python -m trading_bot_lab.market_data <file> --out <dir> [--availability-delay-seconds N]` maps exit codes 0/2/1 as the spec says. `make import-csv FILE=... OUT=...` runs it in the offline `test` service, because importing never needs the network.

### D8. Ordering and determinism
Out-of-order rows are counted (a row whose key is lower than the previous valid key of the same symbol) and then sorted. The report has no wall-clock field. The file hash is computed from the raw bytes before decoding.

### Layout
```
src/trading_bot_lab/market_data/csv_import.py   # format, parsing, quarantine, ImportResult, BarFileError
src/trading_bot_lab/market_data/coverage.py     # DayCoverage, Gap, ImportReport, build_report
src/trading_bot_lab/market_data/report_io.py    # write_import_report
src/trading_bot_lab/market_data/__main__.py     # CLI
tests/fixtures/csv.py                           # helpers that write synthetic canonical CSV to tmp_path
tests/unit/market_data/test_csv_import.py
tests/unit/market_data/test_coverage.py
tests/unit/market_data/test_report_io.py
```
CSV fixtures are generated in `tmp_path` from `synthetic_bar` rows (feed `SYNTHETIC`) instead of being committed as files, so each test shows the data it depends on.

## Risks / Trade-offs

- [Exact-header strictness rejects slightly different exports] → Intended. Adapters (`alpaca-historical-bars` first) write the exact format.
- [In-memory import does not scale to years of data] → Phase-1 volumes are small. `historical-store` will batch per symbol and day.
- [Coverage is computed only for the regular session] → Extended-hours gaps are uninformative for small caps; the counts are still reported.
- [Creating the calendar for each import (~1 s)] → Acceptable for a CLI; injectable for tests and batches.

## Migration Plan

New code only. Rollback: revert the branch.

## Open Questions

- None blocking. The feed label for Alpaca (`IEX` or `SIP`) is decided in `alpaca-historical-bars` after checking the official documentation.
