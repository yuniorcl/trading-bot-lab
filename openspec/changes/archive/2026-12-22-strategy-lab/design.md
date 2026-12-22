## Context

`dashboard-readonly` reads report folders and draws them. `backtest/cli.py` has `load_inputs` (watchlist, strategy YAML, risk and backtest config, bars from the store) and `save_report`. `run_backtest(bars, strategy, settings, calendar)` is pure. `LowerHighShortConfig` is a frozen Pydantic model.

## Goals / Non-Goals

**Goals:**
- From the browser: pick a symbol-day, change parameters, run, see the result, compare, save.
- The same result as `make backtest` with the same inputs.

**Non-Goals:**
- Bar-by-bar replay in the UI and manual entries: `visual-replay`, the next change.
- Several days or several symbols in one lab run: one symbol-day per run, for now.
- Optimisation (grid search over parameters).
- Downloading data from the UI: it needs the Alpaca keys, and the UI never receives `.env`.
- Changing risk or cost settings from the UI: they come from `config/`, as in `make backtest`.

## Decisions

### D1. Logic outside Streamlit, again
`dashboard/lab.py` holds:
- `available_days(store)`: symbol-days in the store, with their count of regular bars, so the user sees when a day is incomplete.
- `LabParameters`: the editable subset, with validation. `apply(config, parameters)` builds a new `LowerHighShortConfig` through `model_copy(update=...)` and re-validation, so the lab can never run a config the YAML loader would reject.
- `run_lab(store, config_dir, symbol, day, parameters)`: loads bars, settings and calendar as `load_inputs` does, makes the eligibility "this symbol on this day only", runs `run_backtest`, and returns the result plus the computed trades and metrics.
- `parameter_differences(a, b)`: which parameters changed between two runs.

`app.py` only draws widgets and calls these.

### D2. Shared input loading
The part of `load_inputs` that loads config, calendar and bars is moved into a helper both use. The CLI keeps the watchlist; the lab replaces it with the single symbol-day. A test runs the CLI path and the lab path on the same day with the same config and compares trades.

### D3. Universe chosen in the lab
Eligibility is `symbol == chosen and day == chosen`, from the open. The manifest adds the reason "universe chosen in the lab, not point-in-time" to `not_certified_reasons`, and records the parameters. The dataset fingerprint covers the bars only.

### D4. Charts from the result, not from files
The lab shows a run before it is saved. The result is converted into the same `OrderRow`, `FillRow` and `EquityRow` records the read model produces, so `price_figure` and `equity_figure` are reused unchanged.

### D5. Session memory and saving
Runs are kept in `st.session_state` (lost on reload; nothing written). **Guardar** calls `save_report` into `reports/lab/<run_id>/`, where run id = `lab-<symbol>-<day>-<short config hash>`. If it exists, it is not overwritten and the page says so.

### D6. Container
The `ui` service mounts `./reports/lab:/app/reports/lab` read-write on top of the read-only project mount. Everything else, including the store, stays read-only. Still no `.env`, still only on 127.0.0.1.

### D7. Added during implementation
- **Strategy config in the manifest.** The config hash covers risk and backtest only, so two runs with different strategy parameters had identical manifests. The manifest now records the validated strategy config, for the CLI too.
- **Eligibility.** The lab loads only the chosen symbol-day, so every bar is eligible; a symbol check there was dead code (mutation M4 survived) and was removed.
- **Display.** Money is shown to the cent and trade times in New York time; the files keep exact values in UTC.

## Risks / Trade-offs

- [Overfitting by trial and error on one day] → a permanent note on the page, and comparison shows only in-sample figures. Proper out-of-sample validation is phase 8.
- [A day with few bars gives misleading results] → the day selector shows regular bars per day (for example 13/390), and the page warns under 300.
- [A long run blocks the page] → one symbol-day is 390 bars; the existing backtest takes milliseconds.
