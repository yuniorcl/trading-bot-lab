## MODIFIED Requirements

### Requirement: Runs are listed from the report folders
The dashboard SHALL list every folder under `reports/backtests/`, `reports/replays/` and `reports/lab/`. A valid run SHALL show:
- run id;
- strategy and version;
- closed trades, net P&L, profit factor and max drawdown;
- certification status with reasons.

A folder missing `manifest.json` or `metrics.json`, or with a file that does not parse, SHALL be listed as INCOMPLETE with the reason and no figures.

#### Scenario: Valid and incomplete runs
- **WHEN** `reports/backtests/` holds one full report and one folder with only `trades.csv`
- **THEN** the full run is listed with its figures, and the other as INCOMPLETE with "manifest.json missing"

#### Scenario: Saved lab runs are listed
- **WHEN** `reports/lab/` holds a saved lab run
- **THEN** it is listed with kind `lab`

### Requirement: Read-only and always labelled as simulation
Every page SHALL start with a SIMULACIÓN banner and show that P&L is simulated. The dashboard SHALL NOT send commands, connect to a broker or download data. It MAY run historical simulations in-process (ADR-012). Its only write SHALL be saving a lab run under `reports/lab/` on an explicit action. The `ui` service SHALL:
- publish only on `127.0.0.1`;
- mount the store and the code read-only, and only `reports/lab` read-write;
- receive no `.env`;
- disable usage statistics.

#### Scenario: Banner on every page
- **WHEN** each page of the app is rendered in a test
- **THEN** its first element contains "SIMULACIÓN"
