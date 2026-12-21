## Why

Phase 3 has every piece of a backtest except a strategy and a way to run it. `config/strategies/lower-high-short.yaml` is a DRAFT with `null` rules, so nothing can run. The user's main strategies are shorts. This change turns **Lower High SHORT** into exact, testable rules chosen by the user (2026-12-22), and adds one command that runs it on stored bars and writes the report (T3.3). It closes phase 3.

## What Changes

- **Lower High SHORT v0.1.0** (`strategies/lower_high_short.py`), on 1-minute regular-session bars, using only bars already closed:
  - **Swing high:**
    - a bar whose high is strictly above the highs of the 2 bars before it and the 2 bars after it;
    - it is confirmed when the 2nd bar after it closes.
  - **Lower high:** the latest confirmed swing high of the day is below the previous one.
  - **Support:** the lowest low of the bars between the two swing highs.
  - **Trigger:** a bar closes below the support → SELL MARKET, which fills at the next bar's open.
  - **Invalidation:** the setup is cancelled if a later bar trades above the lower high before the trigger.
  - **Filters at the trigger:**
    - close between 0.50 and 8.00 USD;
    - close below the session VWAP;
    - between 09:35 and 15:30 ET;
    - the symbol is in the watchlist for that day and was selected before the bar;
    - no earlier entry in that symbol that day.
  - **Gap and float** are not computed: the watchlist (the user's manual selection with its time) defines the universe.
  - **Plan:**
    - stop 1 cent above the lower high;
    - 50 % at 1R and 50 % at 2R;
    - breakeven after the first target;
    - time exit at 15:45 ET.

  Risk sizes the quantity.
- **Strategy config:**
  - `config/strategies/lower-high-short.yaml` gets the rule parameters, validated by a Pydantic model. A `null` parameter is refused.
  - The status stays **DRAFT**: promotion to BACKTESTED needs the user's review of real results.
- **Backtest command** `make backtest`, with no network. It:
  - loads the config, the watchlist and the stored bars of each watchlist symbol-day;
  - runs the strategy with the risk limits and the hypothesis costs;
  - writes the report of `backtest-metrics-report` to `reports/backtests/<run_id>/`.

  The code commit is passed in by `make`. The dataset fingerprint covers the bars and the watchlist.
- **First run:** CSBR 2026-12-18, already stored since phase 1, once the user provides a watchlist with their real selection time. One day is a smoke test, not evidence: `docs/validation.md` asks for 300+ closed trades.

## Capabilities

### New Capabilities
- `lower-high-short`: the rules, filters and exit plan of the strategy.
- `backtest-cli`: running a configured strategy on stored bars and a watchlist, and writing the report.

### Modified Capabilities
- None.

## Impact

- New:
  - `strategies/` package;
  - a strategy config model;
  - `backtest/cli.py` and a `backtest` make target;
  - tests with hand-made bars.
- Modified: `config/strategies/lower-high-short.yaml` (rule parameters, version 0.1.0).
- No new dependency and no network. Reports go to `reports/` (outside git, like the import reports).
