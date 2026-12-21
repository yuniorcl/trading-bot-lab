## Why

Bars now arrive as validated canonical CSV files (Alpaca SIP first). A backtest needs a durable, queryable history: one place per feed, timeframe, symbol and trading day, whose content is fixed, hashed and traceable to its source, so phase 3 can record exactly which data a run used (`RunManifest.dataset hash`). The 5m timeframe must come from 1m bars without partial bars.

## What Changes

- Ingest a canonical CSV: validate it with `import_bar_csv`, then write the valid bars as normalised Parquet partitions `data/store/bars/feed=<FEED>/timeframe=<TF>/symbol=<SYM>/date=<NY day>/bars.parquet`, each with a `manifest.json` (source file name and SHA-256, Parquet SHA-256, row count, availability delay, the day's coverage and the import's quarantine count).
- Partitions are immutable: re-ingesting identical data is a no-op, different data for an existing partition is refused (fail closed).
- Exact types: prices as Parquet `DECIMAL(20,8)` (more decimals are refused, never rounded), volume `BIGINT`, instants as UTC timestamps.
- Read-only loading through DuckDB: `load_bars(symbol, timeframe, feed, first_day, last_day)` verifies each partition's hash against its manifest and returns `MarketBar` values plus a dataset fingerprint (SHA-256 over the partitions used).
- Pure 5m aggregation from 1m bars: clock-aligned buckets, a 5m bar is available only after its bucket closes, and buckets that extend past the data's known end are not emitted.
- Command `make store-bars CSV=... [STORE=data/store]` (offline).
- **New dependency: `duckdb`** (Parquet write/read and queries). No `pyarrow`.

## Capabilities

### New Capabilities
- `bar-store`: ingest, partition layout, manifests, immutability, verified loading and dataset fingerprint.
- `bar-aggregation`: 1m → 5m aggregation without partial bars.

### Modified Capabilities
- None. `bar-csv-import` is reused unchanged.

## Impact

- New code: `src/trading_bot_lab/market_data/store.py`, `market_data/aggregation.py`, store CLI entry; tests under `tests/unit/market_data/`.
- `pyproject.toml`/`uv.lock`: `duckdb` (locked in the `lab` container, approval required).
- `Makefile`: `store-bars`. Data under `data/store/` (gitignored).
