## Context

The pieces that already exist:
- `run_backtest` calls `Strategy.on_bar(bar, history)` with only the symbol's regular-session bars known so far, and turns `EntryProposal`s into risk-checked orders with an exit plan.
- `load_bars` returns the bars and a fingerprint.
- `load_watchlist` returns a point-in-time universe with `is_eligible(symbol, instant)`.
- `build_manifest`, `trades_of`, `compute_metrics` and `write_report` produce the report.

The user chose the rules on 2026-12-22:
- swing confirmed by 2 bars on each side;
- entry on a close below the support, stop at the lower high;
- gap and float come from the watchlist;
- 50 % at 1R, 50 % at 2R, breakeven, one trade per symbol and day.

## Goals / Non-Goals

**Goals:** an unambiguous, versioned Lower High SHORT that uses no future bar, and one command that runs it on stored data and writes the report.

**Non-Goals:**
- First Pullback LONG.
- Computing gap or float.
- Premarket.
- Optimizing parameters.
- Walk-forward splits (phase 8).
- Downloading data inside the command: downloads stay `make fetch-bars`.
- Promoting the strategy's status.

## Decisions

### D1. Swings without lookahead
On each call the strategy looks only at `history`, which holds today's bars of that symbol up to the current bar.

Bar `i` is a swing high when `high[i] > high[j]` for `j` in `i−2, i−1, i+1, i+2`. It can only be known once bar `i+2` is in the history. A tie is not a swing. Only bars of the current New York day count.

### D2. Setup, trigger and invalidation
- The setup is the last two confirmed swing highs `H1` and `H2`, with `H2 < H1`.
- Support is the lowest low strictly between them.
- The trigger is the first bar after `H2` is confirmed whose close is below the support.
- If any bar after `H2`, before the trigger, has a high at or above `H2 + 0.01`, the setup is void: the stop would already have been hit. A new pair of swings can then form a new setup.

### D3. Filters at the trigger bar
- Close between `min_price` and `max_price`.
- Close below the session VWAP: Σ(typical price × volume) / Σ volume over today's regular bars up to now, with typical price = (high + low + close) / 3. With no volume there is no VWAP and no entry.
- The bar's `available_at` is between `entry_window_start` and `entry_window_end` (ET).
- `watchlist.is_eligible(symbol, bar.available_at)`.
- No proposal earlier that day for that symbol.

### D4. Proposal and plan
- SELL MARKET with `requested_quantity` (a high ceiling); risk sizes it to the budget.
- `stop_loss` = `H2 + stop_offset` (0.01).
- Targets: `(1R, 0.5)` and `(2R, 0.5)`, with breakeven ENTRY_PRICE.
- `exit_by` = `time_exit` ET of that day.
- Evidence: `H1`, `H2`, their times, the support, the VWAP and the close.

### D5. Parameters in YAML, validated, versioned
A `LowerHighShortConfig` Pydantic model reads the strategy file: version, timeframe, filters, rule parameters, window and exits. It refuses unknown fields and `null` rules. The strategy's `version` is the file's version, so it ends up in the signal and in the manifest.

### D6. The command composes, it does not decide
`python -m trading_bot_lab.backtest` (`make backtest RUN=… WATCHLIST=… STRATEGY=… [STORE=…] [OUT=…]`) does the following:
1. Loads the lab config, the strategy config and the watchlist.
2. For each watchlist day and symbol, loads the stored 1-minute SIP bars. A missing day is reported and skipped.
3. Builds `BacktestSettings`:
   - risk limits from `risk.yaml`;
   - costs from `cost_estimate`;
   - participation from the costs;
   - short availability from the short assumptions;
   - initial equity from `risk.yaml`.
4. Runs, then writes the report to `OUT/<run_id>/`.

Inputs to the manifest:
- the dataset fingerprint = SHA-256 over the sorted bar fingerprints and the watchlist SHA-256;
- the commit comes from `make`, via the host's `git rev-parse`, because the container has no repository metadata guarantee.

### D7. Tests with hand-made bars
The rules are tested bar by bar with small sequences: swing confirmation timing, tie, lower high, trigger, invalidation, each filter, one trade per day, and no lookahead (a future bar changes nothing earlier).

The command is tested end to end on a temporary store, config and watchlist, with no network.

## Risks / Trade-offs

- [Feeds only have bars in minutes with trades] → swings are computed over the bars that exist. A thin stock leaves gaps, and gaps change what counts as a neighbour bar. The store's coverage report shows how many bars a day has; the first run showed it matters (CSBR: 13 of 390).

- [Swings on 1-minute bars are noisy] → 2 bars of confirmation, as chosen. The parameter is versioned and can be revisited with evidence.
- [The universe is hand-picked] → the watchlist records when each symbol was selected, and the strategy cannot use it earlier.
- [One day of data] → the first run is a smoke test only.

## Migration Plan

The strategy YAML gains its parameters, and its version moves from `0.1.0-draft` to `0.1.0`. Nothing else changes.

## Open Questions

- The first run needs a watchlist row for CSBR 2026-12-18 with the time it was really selected. The user provides it, and it stays outside git.
