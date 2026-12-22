# Quality verification: dashboard-readonly

Date: 2026-12-22. Branch: `feature/dashboard-readonly`. Run in the podman container (python 3.12, uv 0.14.0).

## User decisions applied
- **New dependencies**, approved together with their network install:
  - `streamlit` 1.69.0 and `plotly` 7.2.0, resolved with `make lock` and installed with `make sync`, the only steps with network;
  - lower bounds pinned in `pyproject.toml`;
  - `uv.lock` updated: 480 lines added, including transitive packages.
- **D5:** `orders.csv` in the report.
- **D6:** `ui` service with these properties:
  - published only on 127.0.0.1;
  - code, reports and store mounted read-only;
  - no `.env`;
  - telemetry off;
  - the "Deploy" toolbar hidden.

## Added during implementation (reflected in the specs)
- **Order end times** (backtest-runner, MODIFIED). The session records `ended_at` for every terminal order, and `orders.csv` has the column. Without it, stops and targets could not be drawn over their life.

## Commands and results

| Command | Result |
|---|---|
| `make lock` (network) | Added streamlit v1.69.0, plotly 7.2.0 and their dependencies |
| `make sync` (network) | Installed into the venv volume |
| `make lint` | All checks passed! (3 E501 and 1 UP047 fixed) |
| `make format-check` | 135 files already formatted |
| `make typecheck` (mypy strict) | Success: no issues found in 135 source files. `plotly.*` added to `ignore_missing_imports`, because plotly ships no type information. |
| `make test` (no network) | 869 passed: 849 existing + 20 new, including 4 `AppTest` tests |
| `podman compose up ui` + `curl http://127.0.0.1:8501/_stcore/health` | `200 ok`; `podman port` shows `8501/tcp -> 127.0.0.1:8501` |
| Opened in Chrome at http://localhost:8501 | Ejecuciones lists the real `lhs-csbr-2026-12-18` with SIMULACIÓN, "no certificada" and its reasons. Ejecución shows the old-report note (no `orders.csv`) and the flat equity. Server stopped afterwards (`podman compose down`). |

## TDD cycle
- **Red first:** `orders.csv`, the read model, the charts and the app (import or file errors before the code).
- **Test mistakes found on the first green:**
  1. The CLI test expected 6 report files; it is now 7, as approved.
  2. One comparison test assumed two watchlists with identical content would have different fingerprints. They do not, and that is correct. The unit test now reproduces the spec scenario exactly: only `config_hash` differs.

## Mutations
Each was restored afterwards.

| Mutation | Result |
|---|---|
| A folder without manifest is not flagged | 2 failed |
| Unparsable JSON is not caught | 1 failed |
| Entries not separated by origin | 1 failed |
| Stop segment ignores the end time | 1 failed |
| Axis in UTC instead of New York | 3 failed |
| The banner is not the first warning | 3 failed |
| Cancel time not recorded | 1 failed |

## Traceability
Every `dashboard-readonly` scenario and the modified `backtest-metrics-report` and `backtest-runner` scenarios have a test:
- `tests/unit/dashboard/test_runs.py`;
- `tests/unit/dashboard/test_charts.py`;
- `tests/unit/dashboard/test_app.py`;
- `tests/unit/backtest/test_report.py`.

## Known limits
- A run without orders shows no price chart: the report does not record which symbol-days it covered. Proposed: add the universe to the manifest.
- The UI reads reports, not live engine state. Commands and live snapshots come with phase 5's IPC.
- No authentication: local use only, bound to localhost.

## Result
PASS.
