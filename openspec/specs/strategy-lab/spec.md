# strategy-lab Specification

## Purpose
Strategy lab in the dashboard (ADR-012): choose a stored symbol-day, override the strategy parameters within validation, run it in-process exactly as `make backtest`, compare the runs of the session and save one on demand under `reports/lab/`.
## Requirements
### Requirement: Choose a symbol-day from the store
The lab SHALL list the symbol-days present in the store with their count of regular-session bars. A day with fewer than 300 regular bars SHALL be shown with a warning.

#### Scenario: Incomplete day is flagged
- **WHEN** the store holds CSBR 2026-12-18 with 13 regular bars
- **THEN** the lab lists it as "CSBR 2026-12-18 · 13/390" with an incomplete-data warning

### Requirement: Parameters are overridden within validation
The lab SHALL start from the strategy YAML and let the user override:
- swing confirmation bars and stop offset;
- minimum and maximum price, and the below-VWAP filter;
- premarket on or off;
- entry window start and end, and time exit;
- target R multiples.

The resulting config SHALL pass the same validation as the YAML loader. An invalid combination SHALL be rejected with the reason and SHALL NOT run.

#### Scenario: Invalid override
- **WHEN** the user sets the entry window end before its start
- **THEN** the lab shows the validation error and does not run

#### Scenario: Premarket window needs premarket
- **WHEN** the user sets the entry window start at 07:00 with premarket off
- **THEN** the lab shows the validation error and does not run

### Requirement: A lab run equals the backtest
A lab run SHALL use the same bars, risk, cost and backtest settings, calendar and strategy as `make backtest`. With the same config and a watchlist selecting the same symbol-day at the open, it SHALL produce the same orders, fills and trades.

The universe is the chosen symbol-day. The manifest SHALL add "universe chosen in the lab, not point-in-time" to the not-certified reasons and SHALL record the parameters.

#### Scenario: Same trades as the CLI
- **WHEN** the pattern day is run from the CLI with a watchlist row for the symbol at 09:30 ET, and from the lab with the default parameters
- **THEN** both produce the same fills and trades

### Requirement: Compare runs of the session
The lab SHALL keep the runs made in the browser session and show, for any two or more, their metrics side by side and the parameters that differ.

#### Scenario: One parameter changed
- **WHEN** two runs differ only in the stop offset
- **THEN** the comparison lists only `stop_offset` as changed

### Requirement: Save a run explicitly
Saving SHALL write the normal report files to `reports/lab/<run_id>/`, where the run id holds the symbol, the day and a short hash of the config. It SHALL NOT overwrite an existing folder. Nothing SHALL be written without the explicit save action.

#### Scenario: Save twice
- **WHEN** the same run is saved twice
- **THEN** the second save writes nothing and reports that the run already exists

