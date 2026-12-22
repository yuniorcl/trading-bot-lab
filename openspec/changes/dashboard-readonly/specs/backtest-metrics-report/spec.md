## MODIFIED Requirements

### Requirement: Report files are byte-stable and never overwrite
`write_report` SHALL write `manifest.json`, `metrics.json`, `trades.csv`, `fills.csv`, `orders.csv`, `equity.csv` and `summary.md`, with:
- decimals as exact strings;
- UTC ISO-8601 times;
- sorted JSON keys;
- no wall-clock time.

`orders.csv` SHALL hold one row per order in submission order, with:
- client id, symbol, purpose, side, type;
- quantity, filled quantity, limit, stop and stop-loss prices;
- status, submission time, end time (`ended_at`, empty while working), origin and strategy.

If any target file exists, it SHALL write nothing and fail.

#### Scenario: Same run, same bytes
- **WHEN** the same result is written to two folders
- **THEN** every file is byte-identical

#### Scenario: Refuses to overwrite
- **WHEN** `metrics.json` already exists in the folder
- **THEN** the write fails and no file in the folder changes

#### Scenario: Orders are written
- **WHEN** a run has an entry and its attached stop
- **THEN** `orders.csv` has a header and two rows: the OPEN entry first, then the CLOSE stop
