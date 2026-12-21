# bar-store Specification

## Purpose
Keep validated bars as immutable, hash-verified Parquet partitions per feed, timeframe, symbol and New York day, and load them read-only through DuckDB with a dataset fingerprint for reproducible runs (ADR-003).
## Requirements
### Requirement: Validated bars are stored as daily partitions
Ingesting a canonical CSV SHALL first validate it with `import_bar_csv` (a rejected file stores nothing) and then store the valid bars grouped by feed, timeframe, symbol and New York trading day, at `bars/feed=<FEED>/timeframe=<TF>/symbol=<SYM>/date=<YYYY-MM-DD>/bars.parquet` under the store root, sorted by `open_at`. Quarantined rows SHALL NOT be stored. Each stored bar SHALL keep `open_at`, `close_at`, `available_at`, OHLC, volume and feed.

#### Scenario: Two days, one file
- **WHEN** a file with CSBR bars on 2026-12-17 and 2026-12-18 is ingested
- **THEN** two partitions exist, one per New York trading day

#### Scenario: Rejected file
- **WHEN** the file has a wrong header
- **THEN** nothing is written to the store

### Requirement: Values are stored exactly
Prices SHALL be stored as decimals with 8 fractional digits and read back equal to the imported `Decimal` values. A price with more than 8 fractional digits SHALL make the ingest fail before any partition is written, instead of being rounded. Volumes SHALL be stored as 64-bit integers and instants as UTC timestamps.

#### Scenario: Round trip
- **WHEN** bars with prices `5.6527`, `0.00001` and `12` are stored and loaded
- **THEN** the loaded bars are equal to the imported bars

#### Scenario: Too many decimals
- **WHEN** a bar has price `1.123456789`
- **THEN** the ingest fails naming the value, and no partition is written

### Requirement: Each partition has a manifest
Every partition SHALL have a `manifest.json` with:
- the source file name and its SHA-256, and the format `bar-csv/1`;
- the Parquet file's SHA-256 and row count;
- feed, timeframe, symbol, trading day and availability delay;
- that day's coverage from the import report (counts per session, expected and present regular bars, gap count) and the import's quarantined row count.

#### Scenario: Manifest content
- **WHEN** a partition is written
- **THEN** its manifest's Parquet hash equals the SHA-256 of `bars.parquet` and its row count equals the stored bars

### Requirement: Partitions are immutable
Writing a partition that already exists SHALL be a no-op when the new Parquet bytes are identical, and SHALL be refused, for the whole ingest and before writing anything, when they differ. Parquet output SHALL be byte-identical for identical input.

#### Scenario: Re-ingest same file
- **WHEN** the same CSV is ingested twice
- **THEN** the second ingest reports every partition as unchanged and no file is modified

#### Scenario: Conflicting data
- **WHEN** a different file with other values for an existing partition is ingested
- **THEN** the ingest is refused naming the partition, and no partition (old or new) is modified

### Requirement: Loading is read-only and verified
`load_bars(store_root, symbol, timeframe, feed, first_day, last_day)` SHALL read the partitions of that range through DuckDB without modifying the store, check each Parquet file's SHA-256 against its manifest, and return the bars sorted by `open_at` together with the partitions used and a dataset fingerprint: the SHA-256 of the sorted lines `<partition path> <parquet sha256>`. Days without a partition SHALL be listed as missing, not invented.

#### Scenario: Fingerprint is stable
- **WHEN** the same range is loaded twice
- **THEN** the fingerprints are equal, and changing any stored partition changes it

#### Scenario: Tampered partition
- **WHEN** a `bars.parquet` no longer matches its manifest hash
- **THEN** loading fails naming the partition

#### Scenario: Missing day
- **WHEN** the range covers a trading day with no partition
- **THEN** that day is reported as missing and no bars are created for it

