## Why

Every backtest needs a universe defined before seeing results (`docs/validation.md`). For small caps the main bias is choosing symbols in hindsight (the day's winners) and using information that did not exist yet, such as a float published later. `docs/trading-rules.md` makes the manual scanner a universe source and asks to record each selection with its timestamp; the backlog forbids inventing float. Today the lab has bars but no record of *why and when* a symbol-day was selected.

## What Changes

- A watchlist file format (`watchlist/1`, CSV): one row per trading day and symbol, with the UTC instant of selection, its source (for example `manual-scanner`) and an optional note; optional float with its own as-of date and source, all three or none.
- A strict loader that rejects the whole file and lists every problem with its line: wrong header, invalid symbol, non-trading day, selection made after that day's session ended (hindsight), float dated after the trading day (lookahead), incomplete float, duplicate day and symbol.
- Point-in-time queries: the symbols of a day, and whether a symbol is eligible at an instant (only from its `selected_at` onward and within its trading day). Unknown float stays unknown (`None`).
- The watchlist file's SHA-256, for the future `RunManifest`.
- `make check-watchlist FILE=...` (offline) printing a summary; exit 0 valid, 1 rejected.
- No new dependency. No filters computed from prices (price range, gap %): those belong to strategies (phases 2–3).

## Capabilities

### New Capabilities
- `watchlist`: point-in-time universe record, validation and eligibility queries.

### Modified Capabilities
- None.

## Impact

- New code: `src/trading_bot_lab/market_data/watchlist.py`, `watchlist_cli.py`; tests in `tests/unit/market_data/`.
- Watchlists live in `data/watchlists/` (gitignored, like all research data); a synthetic example is documented.
- `Makefile`: `check-watchlist`. Closes phase 1's planned changes.
