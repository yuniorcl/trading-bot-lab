## Why

The user wants to pick a stock and a day, see how the strategy decides entry, stop and exit, change its parameters and run it again. The engine already does this (`make backtest`), but only from the terminal, and the phase 4 screen is read-only: you cannot choose the day or press run. ADR-012 allows the UI to run historical simulations in-process, because they are pure and deterministic and touch no broker.

## What Changes

- **New page: Laboratorio.**
  - Choose a symbol and a day from what is in the store.
  - The strategy is Lower High SHORT, with its YAML values as defaults. The user can change, within validated ranges:
    - swing confirmation bars, stop offset;
    - price range and the below-VWAP filter;
    - entry window and time exit;
    - target R multiples.
  - **Ejecutar** runs the backtest in-process and shows at once: the chart (same as the run page), trades, metrics and the risk decisions that blocked entries.
  - Each run in the session is kept, so the user can compare it with the previous ones: metrics side by side and which parameters changed.
  - **Guardar** writes the run to `reports/lab/<run_id>/` with the normal report files. It never overwrites. It is the only thing the UI writes.
- **Universe.** The lab does not need a watchlist: the chosen symbol-day is the universe. The run is marked not certified, with the reason "universe chosen in the lab, not point-in-time".
- **Same result as `make backtest`.** The lab calls the same functions: same bars, config and parameters give the same trades.
- **Runs list** also reads `reports/lab/`.
- **`ui` service:** `reports/lab` is mounted read-write; everything else stays read-only.
- **A note on the page:** tuning on few days overfits; validate on other days before trusting a change.

Data comes first: 2–3 full days of active small caps, downloaded with the existing `make fetch-bars` (network, with the user's approval of the symbols and days). No code is needed for that.

Not in this change (next change, `visual-replay`): the chart advancing bar by bar with manual entries.

## Capabilities

### New Capabilities
- `strategy-lab`: choose a symbol-day, override parameters, run in-process, compare runs in the session, save a run.

### Modified Capabilities
- `backtest-metrics-report`: the manifest records the strategy config used and any extra not-certified reason. Added during implementation: without it, two runs with different parameters looked identical in their manifests (the config hash only covers risk and backtest).
- `dashboard-readonly`: the runs list includes `reports/lab/`; the UI may run historical simulations and save lab runs, and still sends no commands and touches no broker.

## Impact

- New: `dashboard/lab.py` (pure: parameter overrides, run, comparison) and the Laboratorio page in `dashboard/app.py`.
- `compose.yaml`: `reports/lab` read-write in the `ui` service.
- Docs: ADR-012, `docs/roadmap.md` (two changes before phase 5), `docs/architecture.md`, `docs/data-and-execution.md`, `docs/security.md`, `docs/status.md`.
- No new dependencies. No network in tests.
