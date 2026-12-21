# alpaca-bar-download Specification

## Purpose
Download historical bars from Alpaca Market Data (`/v2/stocks/bars`) reproducibly and safely: explicit parameters, pagination to the end, fail-closed error and rate-limit policy, credentials never stored or shown, raw pages kept byte for byte with a manifest (ADR-010).
## Requirements
### Requirement: Requests are explicit and reproducible
A download SHALL request `GET https://data.alpaca.markets/v2/stocks/bars` with `symbols`, `timeframe` (`1Min` for `1m`, `5Min` for `5m`), `start` and `end` as RFC-3339 UTC instants, and SHALL always send `feed=sip`, `adjustment=raw`, `asof=-`, `sort=asc` and `limit=10000` explicitly instead of relying on server defaults. Symbols SHALL match the `MarketBar` symbol rule and `start` SHALL be before `end`; otherwise the download SHALL be refused before any request.

#### Scenario: Default-free request
- **WHEN** bars for `ABCD,WXYZ` 1m are requested for 2026-03-06 13:00–21:00 UTC
- **THEN** the first request carries every listed parameter with those values

#### Scenario: Invalid symbol
- **WHEN** a symbol is `abcd`
- **THEN** the download is refused and no request is made

### Requirement: Pagination is followed to the end
The downloader SHALL repeat the request with `page_token` set to the previous `next_page_token` until it is `null`, and SHALL store each page in order. A repeated token SHALL stop the download as an error.

#### Scenario: Three pages
- **WHEN** the server returns tokens `A`, `B`, then `null`
- **THEN** three requests are made, the 2nd with `page_token=A` and the 3rd with `page_token=B`, and three pages are stored

#### Scenario: Repeated token
- **WHEN** the server returns token `A` twice
- **THEN** the download fails as incomplete

### Requirement: Credentials never leak
Credentials SHALL be read only from the environment variables `ALPACA_DATA_API_KEY_ID` and `ALPACA_DATA_API_SECRET_KEY` and sent only in the `APCA-API-KEY-ID` and `APCA-API-SECRET-KEY` headers. Missing credentials SHALL stop the command before any request. No stored file, log line or error message SHALL contain a credential value.

#### Scenario: Missing credentials
- **WHEN** either variable is empty or absent
- **THEN** the command fails naming the missing variable, without making a request

#### Scenario: Secret not stored
- **WHEN** a download completes or fails
- **THEN** neither credential value appears in any written file or in the error message

### Requirement: Errors fail closed
- `400`, `401`, `403` and any other unexpected status SHALL stop the download with an error that includes the status and the server message (not the headers).
- `429` SHALL wait until `X-RateLimit-Reset` (or 60 s if absent) and retry, at most 5 times per page.
- `5xx` and network errors SHALL retry at most 3 times per page with increasing waits.
- A response that is not a JSON object with `bars` and `next_page_token` SHALL stop the download.

Waiting SHALL go through an injectable sleep function, so tests do not wait.

#### Scenario: Plan does not cover the data
- **WHEN** the server answers 403
- **THEN** the download fails as incomplete, with the status in the error

#### Scenario: Rate limited
- **WHEN** the server answers 429 with `X-RateLimit-Reset` 30 seconds ahead, then 200
- **THEN** the downloader sleeps about 30 seconds and the page is stored

#### Scenario: Persistent server error
- **WHEN** the server answers 500 four times
- **THEN** the download fails as incomplete after 3 retries

### Requirement: Raw pages and manifest are stored immutably
Each download SHALL write into a new directory (refusing an existing one):
- `page-0001.json`, `page-0002.json`, ...: the exact response bytes;
- `manifest.json`: provider, endpoint, every request parameter except `page_token`, the page count and the SHA-256 of each page, the download start and end UTC time, and a status `complete` or `incomplete` with the error reason.

Pages already received SHALL be kept when a download fails, with status `incomplete`.

#### Scenario: Complete download
- **WHEN** a two-page download succeeds
- **THEN** both pages are stored byte for byte and the manifest says `complete` with their hashes

#### Scenario: Failed download
- **WHEN** the second page fails with 401
- **THEN** the first page is kept and the manifest says `incomplete` with the reason

