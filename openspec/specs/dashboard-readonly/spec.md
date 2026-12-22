# dashboard-readonly Specification

## Purpose
Read-only Streamlit dashboard (`make ui`) over the report folders and the bar store: lists runs, charts what the bot and the user did, shows equity and compares runs. It never writes, starts runs or sends commands, and every page is labelled SIMULACIÓN.
## Requirements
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

### Requirement: The run chart shows bars and what the bot did
For a symbol-day of a run, the chart SHALL draw:
- candlesticks from the store in 1m or 5m, and the session VWAP;
- markers for entries submitted, told apart by origin (STRATEGY or MANUAL);
- fills at their price;
- stops and target limits as segments over their life.

#### Scenario: Entry, fill and stop
- **WHEN** a run has a SELL MARKET entry submitted at 09:40 ET, filled at 09:41 ET at 5.18440, and a stop at 5.81 cancelled at 09:50 ET
- **THEN** the figure has a STRATEGY entry marker at 09:40, a fill marker at 5.18440, and a stop segment at 5.81 from 09:41 to 09:50

#### Scenario: Report without orders
- **WHEN** a run folder has no `orders.csv`
- **THEN** the chart shows the fills only, with a note that orders are not available

### Requirement: Equity and comparison
The run page SHALL show the equity curve: initial equity + realized + unrealized per bar. The comparison page SHALL show the metrics of two or more selected runs side by side, and the manifest fields that differ between them.

#### Scenario: Compare two runs
- **WHEN** two runs differ only in their config hash
- **THEN** the comparison lists `config_hash` as the only differing manifest field

### Requirement: Read-only and always labelled as simulation
Every page SHALL start with a SIMULACIÓN banner and show that P&L is simulated. The dashboard SHALL NOT send commands, connect to a broker or download data. It MAY run historical simulations in-process (ADR-012). Its only write SHALL be saving a lab run under `reports/lab/` on an explicit action. The `ui` service SHALL:
- publish only on `127.0.0.1`;
- mount the store and the code read-only, and only `reports/lab` read-write;
- receive no `.env`;
- disable usage statistics.

#### Scenario: Banner on every page
- **WHEN** each page of the app is rendered in a test
- **THEN** its first element contains "SIMULACIÓN"

