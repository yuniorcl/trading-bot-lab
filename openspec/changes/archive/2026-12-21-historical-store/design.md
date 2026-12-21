## Context

Phase 1. Real bars are available as canonical `bar-csv/1` files (Alpaca SIP via `alpaca-historical-bars`) and validated by `import_bar_csv`. ADR-003 fixes Parquet for history and DuckDB for analysis; `docs/architecture.md` asks for "Parquet por fuente/símbolo/fecha con raw inmutable y dataset normalizado; DuckDB consultas de solo lectura". Phase 3 needs a dataset hash for `RunManifest`.

## Goals / Non-Goals

**Goals:**
- A partitioned, immutable, hash-verified bar store with exact values.
- A typed read path that returns `MarketBar` values and a fingerprint of the data used.
- 1m → 5m aggregation that never exposes a partial bar.

**Non-Goals:**
- Storing raw data again (raw stays as Alpaca pages and canonical CSV, already immutable and hashed).
- Persisting 5m bars, free-form SQL for notebooks, corporate actions, universe selection (`watchlist-universe`), replacing or deleting partitions.

## Decisions

### D1. Only one new dependency: DuckDB
DuckDB writes Parquet (`COPY ... TO ... (FORMAT parquet)`), reads it (`read_parquet`) and returns `DECIMAL` as Python `Decimal`, so it covers ADR-003 alone.
- *Alternative:* pyarrow (+ DuckDB). The reference Parquet library, but a second, heavier dependency with no consumer that DuckDB cannot serve.
- **Spike first (task 1):** confirm in the container that (a) writing the same rows twice gives byte-identical files with one thread, (b) `DECIMAL(20,8)` and `TIMESTAMPTZ` round-trip exactly to `Decimal` and UTC `datetime`. If (a) fails, stop and propose pyarrow (needs approval).

### D2. Layout and partition key
`<store>/bars/feed=<FEED>/timeframe=<TF>/symbol=<SYM>/date=<NY day>/{bars.parquet, manifest.json}`. The trading day is the New York date of `open_at` (same rule as the coverage report). One partition is a small file (≤ 960 rows for 1m), which keeps immutability checks and hashes cheap.

### D3. Schema
`symbol VARCHAR, timeframe VARCHAR, open_at TIMESTAMPTZ, close_at TIMESTAMPTZ, available_at TIMESTAMPTZ, open/high/low/close DECIMAL(20,8), volume BIGINT, feed VARCHAR`. Scale 8 covers sub-penny prints (`5.6527`) and tiny prices (`0.00001`); a value needing more digits is refused (no rounding). `available_at` is stored so loading needs no recomputation and the delay used is fixed per partition (also in the manifest).

### D4. Two-phase ingest (all or nothing)
1. Import and validate; group by partition; build every Parquet file in a temporary directory inside the store root.
2. For each partition compare with the existing one: missing → new; identical bytes → unchanged; different → conflict. Any conflict or any refused value aborts before touching the store.
3. Move new partitions into place (`os.replace` of a fully written directory; same filesystem). The result lists new / unchanged partitions.
Single writer assumed (ADR-003); no locking in this change.

### D5. Manifest
Written with `json.dumps(sort_keys=True, indent=2)`; contains no wall-clock time, so identical input gives identical manifests too. Coverage is copied from the import report's `DayCoverage` of that symbol-day.

### D6. Read path
`load_bars` lists the expected partitions for the trading days in `[first_day, last_day]` (from `UsEquityCalendar`), verifies each `bars.parquet` SHA-256 against its manifest, then runs one read-only DuckDB query (in-memory connection, `SET TimeZone='UTC'`, `read_parquet([...])`, `ORDER BY open_at`). Rows become `MarketBar` (invariants re-checked). Result: `LoadedBars(bars, partitions, missing_days, fingerprint)`. Fingerprint: SHA-256 of `"\n".join(sorted(f"{relative_path} {sha256}"))`.

### D7. Aggregation is pure and on read
`aggregate_to_five_minutes(bars, *, data_end, availability_delay)` in `aggregation.py`, no IO. `data_end` is the exclusive end of the known 1m data (for a full-day download: the end of the extended session); buckets with `close_at > data_end` are dropped. ET offsets are whole hours, so UTC 5-minute alignment equals ET alignment, and every session boundary (04:00, 09:30, 16:00, 13:00 early close, 20:00) is 5m-aligned.

### D8. Command
`python -m trading_bot_lab.market_data.store_cli ingest <csv> --store data/store [--availability-delay-seconds N]`; `make store-bars CSV=... [STORE=...]` in the offline `test` service. Exit 0 stored (new or unchanged), 1 refused (rejected file, conflict, unrepresentable value).

### Layout
```
src/trading_bot_lab/market_data/store.py        # ingest, partitions, manifest, load_bars, fingerprint
src/trading_bot_lab/market_data/store_cli.py    # CLI (python -m trading_bot_lab.market_data.store_cli)
src/trading_bot_lab/market_data/aggregation.py  # 1m -> 5m
tests/unit/market_data/test_store.py
tests/unit/market_data/test_aggregation.py
```

## Risks / Trade-offs

- [DuckDB Parquet bytes might change between DuckDB versions] → version locked in `uv.lock`; an upgrade that changes bytes shows up as conflicts on re-ingest, never as silent rewrites.
- [Scale 8 is a choice] → refusal is explicit; widening the scale later is a new store version.
- [One file per symbol-day means many small files] → fine for phase-1 volumes; compaction is a later concern.
- [Missing 1m bars inside a 5m bucket are treated as "no trades"] → consistent with Alpaca semantics; the coverage report already shows the gaps.

## Migration Plan

New code plus `duckdb` in `uv.lock`. Rollback: revert the branch and `uv sync`.

## Open Questions

- None blocking.
