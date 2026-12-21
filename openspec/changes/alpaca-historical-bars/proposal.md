## Why

The lab has a validated canonical bar format (`bar-csv/1`) but no real data. ADR-010 makes Alpaca Market Data the first real source: historical, consolidated (SIP) bars are free on the Basic plan when older than 15 minutes. Without real bars no hypothesis can be examined in phase 3.

## What Changes

- Download 1m (or 5m) historical bars from `GET /v2/stocks/bars` for a list of symbols and a UTC interval, with `feed=sip`, `adjustment=raw` and `asof=-` sent explicitly, following `next_page_token` to the end.
- Store every response page **unchanged** (raw, immutable) with a request manifest: parameters, page hashes and status. Credentials never appear in any file, log or error.
- Convert the raw pages, offline and deterministically, into a canonical `bar-csv/1` file with `feed=SIP`, preserving exact prices (JSON numbers are parsed as Decimal, never as float).
- Validate the result with the existing `import_bar_csv`, so the coverage report and quarantine come from the same code as any other source.
- Fail closed: authentication (401), plan (403) and request (400) errors stop the download; 429 waits until `X-RateLimit-Reset` with a retry limit; 5xx retries a limited number of times. An incomplete download produces no canonical CSV.
- New commands: `make fetch-bars SYMBOLS=... START=... END=... OUT=...` (network, credentials from `.env`, dedicated compose service `fetch`) and `make convert-bars RAW=... OUT=...` (offline).
- No new dependency: HTTP with `urllib.request` behind a small injectable transport so tests use recorded fake responses and no network.

## Capabilities

### New Capabilities
- `alpaca-bar-download`: request building, pagination, credentials handling, error and rate-limit policy, raw storage and manifest.
- `alpaca-bar-conversion`: raw pages to canonical `bar-csv/1`, exact decimals, symbol/timeframe mapping and determinism.

### Modified Capabilities
- None. `bar-csv-import` and `data-coverage-report` are reused unchanged.

## Impact

- New code: `src/trading_bot_lab/market_data/alpaca/` (`client.py`, `download.py`, `convert.py`, `__main__.py`); tests with recorded fake pages in `tests/fixtures/alpaca/`.
- `compose.yaml`: new `fetch` service (network, `env_file: .env`); `lab` and `test` stay without credentials.
- `Makefile`: targets `fetch-bars` and `convert-bars`.
- Data under `data/raw/alpaca/` and `data/canonical/` (gitignored). Downloaded data is for personal research only and is not redistributed.
- First real network call: only after artifact approval, with the user's `.env` in place and an explicit "go" for the first download.
