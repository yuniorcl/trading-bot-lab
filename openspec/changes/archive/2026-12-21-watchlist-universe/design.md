## Context

Phase 1, last planned change. Bars come from Alpaca with `asof=-` (no symbol remapping) and are stored per feed, timeframe, symbol and New York day. `docs/trading-rules.md`: "El scanner manual es una fuente de universo; registrar selección y timestamp para evitar sesgo"; float only "si point-in-time". `docs/validation.md`: universe defined before seeing results. The user currently selects symbols manually (DAS/TradingView scanners); no scanner API is in scope.

## Goals / Non-Goals

**Goals:**
- A simple, hand-editable record of which symbol-days were selected, when and by what source.
- Fail-closed validation of the two classic leaks: hindsight selection and future float.
- Point-in-time eligibility that later phases can call instead of re-implementing the rule.

**Non-Goals:**
- Computing filters from data (price 0.50–8, gap ≥ 20 %, relative volume): strategy rules for phases 2–3, applied *within* the watchlist.
- Downloading float or fundamentals, corporate actions (splits, renames, delistings), an automatic scanner.
- Fetching bars for every watchlist entry in one command (a natural follow-up once the format is stable).

## Decisions

### D1. CSV with an exact header (`watchlist/1`)
Same choice as `bar-csv/1`: readable, editable in any tool, exact header avoids silent column mistakes. `note` is the last column so free text can be quoted by the CSV writer if it contains commas.

### D2. Whole-file rejection, all problems at once
Unlike bars, a watchlist is small and hand-made: one wrong row means the universe definition is wrong, so the whole file is rejected (no partial universe). The error lists every problem with its line so it can be fixed in one pass.

### D3. Hindsight and lookahead rules
- `selected_at` must be before the end of the trading day's extended session (20:00 New York, from `UsEquityCalendar`; the session window is fixed by `market-calendar`). Selecting the night before or during the day is valid; after the close it is hindsight.
- `float_as_of` must be on or before `trading_day`. A float dated later is information from the future.
- Selection *before* the trading day is allowed without limit (a weekly list is legitimate).

### D4. Eligibility from `selected_at` onward, within the day
`is_eligible(symbol, instant)`: `instant` UTC, New York date of `instant` == `trading_day`, `instant >= selected_at`. A symbol selected at 09:45 ET cannot be traded on a 09:35 signal: the backtest must not use the universe before it existed.

### D5. Domain shape
Frozen dataclasses: `FloatInfo(shares: int, as_of: date, source: str)`, `WatchlistEntry(trading_day, symbol, selected_at, source, float_info: FloatInfo | None, note)`, `Watchlist(entries, file_name, sha256)` with `symbols_for(day)` and `is_eligible(symbol, instant)` (rich object, not a bag of rows). `float_info` is `None` when unknown; nothing estimates it.

### D6. Where watchlists live
`data/watchlists/` (gitignored like all research data). The file hash goes into each future `RunManifest`, which is what proves the universe was fixed before the run. Versioning watchlists in Git remains possible later if the user wants it.

### D7. Command
`python -m trading_bot_lab.market_data.watchlist_cli <file>`; `make check-watchlist FILE=...` in the offline `test` service.

## Risks / Trade-offs

- [`selected_at` is self-reported] → the lab cannot prove when a manual selection happened; the rule blocks obvious hindsight and the hash fixes the file before a run. Exporting scanner logs with timestamps would make it auditable (future).
- [Ticker renames] → the entry names the ticker as traded that day, matching `asof=-` downloads; mapping across renames is out of scope.
- [Survivorship] → recording selections day by day, including losers and delisted names, is the mitigation; the format does not filter anything out.

## Migration Plan

New code only. Rollback: revert the branch.

## Open Questions

- None blocking.
