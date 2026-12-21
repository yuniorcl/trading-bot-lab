## Context

`bar-csv-import` and `data-coverage-report` are archived. ADR-010 approved Alpaca Market Data as the first real source, download only. Checked on 2026-12-21 against the official OpenAPI of `GET /v2/stocks/bars` (updated 2026-12-14):
- Parameters: `symbols`, `timeframe` (`1Min`, `5Min`...), `start`/`end` (RFC-3339, inclusive), `limit` (1–10000, total across symbols), `adjustment` (default `raw`), `asof` (default today, `-` skips symbol mapping), `feed` (default `sip`), `sort`, `page_token`.
- Bar fields: `t` (RFC-3339, nanosecond precision), `o`/`h`/`l`/`c` (JSON double), `v` (int64), `n`, `vw`.
- Response: `{"bars": {symbol: [bar...]}, "next_page_token": string|null}`; status codes 400/401/403/429/500; headers `X-RateLimit-Limit/Remaining/Reset`.
- Basic plan: SIP history since 2016 except the latest 15 minutes, 200 requests per minute.

## Goals / Non-Goals

**Goals:**
- A reproducible, auditable download (raw bytes + manifest) that never leaks credentials.
- An offline, deterministic conversion into `bar-csv/1` that reuses the existing validator.

**Non-Goals:**
- Real-time data, WebSocket, trades/quotes, corporate actions, the Trading API (no orders, no accounts).
- Parquet store and manifest catalogue (`historical-store`), universe selection (`watchlist-universe`).
- Scheduling, incremental updates, concurrency.

## Decisions

### D1. Explicit parameters, including `asof=-`
Every parameter that has a server default is sent explicitly, so a stored manifest fully describes the request. `asof` defaults to *today*, which makes the same request return different data on different days (symbol remapping): `asof=-` turns mapping off and keeps downloads reproducible. Trade-off: data recorded under an old ticker is not merged into the new one; the universe change will handle symbol history explicitly.
`adjustment=raw`: the execution model needs unadjusted prices (`docs/data-and-execution.md`).

### D2. Small transport port, stdlib HTTP
`HttpTransport` Protocol with a single `get(url, headers) -> HttpResponse(status, headers, body: bytes)`. Production adapter: `urllib.request` with a 30 s timeout. Tests inject a scripted fake that returns recorded pages and records requests, so pagination, retries and secrecy are tested with no network and no mocking library. This port exists because it has a consumer (the downloader) and a test double; no generic HTTP abstraction beyond that.
- *Alternative:* `httpx` + `MockTransport`, cleaner, but it is a new dependency for one GET.

### D3. Credentials
`AlpacaCredentials(key_id, secret_key)` is a frozen dataclass with `repr=False` on both fields, built by `credentials_from_env(environ)` that names the missing variable without printing values. Credentials reach the code only through the dedicated compose service `fetch` with `env_file: .env`; `lab` and `test` never receive them. Claude never opens `.env`. A test writes a complete and a failed download with sentinel credential values and asserts they appear in no output file and no exception text.

### D4. Error and retry policy
Per page: 429 → sleep until `X-RateLimit-Reset` (epoch seconds, minimum 1 s, 60 s if absent), at most 5 times; 5xx or `URLError`/timeout → sleep 2, 4, 8 s, at most 3 retries; any other non-200 → stop. The error message includes status and up to 500 characters of the body, never headers. `sleep` and `now` are injected (`Callable`s) for tests.

### D5. Raw layout and manifest
```
data/raw/alpaca/<OUT>/page-0001.json ...   # exact bytes, never rewritten
data/raw/alpaca/<OUT>/manifest.json        # written at the end (complete or incomplete)
```
Manifest fields: `provider`, `endpoint`, `params` (without `page_token`), `pages` (file + sha256), `started_at`, `finished_at` (UTC; wall clock is legitimate here as provenance), `status`, `error`. Directory creation uses `mkdir(exist_ok=False)` to refuse reuse.

### D6. Conversion with exact decimals
`json.loads(text, parse_float=Decimal, parse_int=Decimal)` keeps the JSON text exactly. Prices are written with `format(value, "f")` (plain notation, no exponent, no added digits). Volume must be integral (`value == value.to_integral_value()`), written as `int`. `t` may carry a fractional part (up to nanoseconds) only if it is all zeros (Alpaca bar timestamps are whole minutes); otherwise the conversion fails. Output: a new directory `data/canonical/<name>/` holding `<raw-dir-name>.csv` (rows sorted), `report.json` and `quarantine.csv` (from `import_bar_csv` + `write_import_report`). Nothing is written when the conversion is refused.

### D7. Commands
- `python -m trading_bot_lab.market_data.alpaca fetch --symbols ABCD,WXYZ --timeframe 1m --start 2026-03-06T09:00:00Z --end 2026-03-06T23:59:00Z --out data/raw/alpaca/<name>`
- `python -m trading_bot_lab.market_data.alpaca convert --raw data/raw/alpaca/<name> --out data/canonical/<name>`
- `make fetch-bars ...` runs in the `fetch` service; `make convert-bars ...` runs in the offline `test` service.

### Layout
```
src/trading_bot_lab/market_data/alpaca/__init__.py
src/trading_bot_lab/market_data/alpaca/client.py     # credentials, HttpTransport, UrllibTransport, request building
src/trading_bot_lab/market_data/alpaca/download.py   # pagination, retries, raw + manifest
src/trading_bot_lab/market_data/alpaca/convert.py    # raw -> bar-csv/1, then validation
src/trading_bot_lab/market_data/alpaca/__main__.py   # fetch / convert CLI
tests/fixtures/alpaca.py                             # page builders + ScriptedTransport
tests/unit/market_data/alpaca/test_*.py
```

## Risks / Trade-offs

- [The free plan might refuse SIP for some ranges (403)] → fail closed with the status; fallback to `iex` only by a new explicit decision, labelled `IEX`.
- [Rate limit 200/min] → `limit=10000` keeps one trading day of one symbol in one page (≤ 960 1m bars).
- [Minutes without trades have no bar] → normal for small caps; the coverage report shows them as gaps, never filled.
- [`asof=-` ignores renames] → documented; handled in `watchlist-universe`.
- [Alpaca terms of use] → data stays local (`data/` is gitignored), personal research only.

## Migration Plan

New code only plus a new compose service. Rollback: revert the branch.

## Open Questions

- First real download (symbol and date) is chosen by the user after implementation; it needs `.env` and an explicit go.
