# backtest-metrics-report Specification

## Purpose
Trades rebuilt from the fills of a backtest run, the metrics of docs/validation.md (undefined ratios stay undefined), a run manifest that says whether the run can certify anything, and byte-stable report files that are never overwritten.
## Requirements
### Requirement: Trades are built from fills
A trade SHALL start with the fill that leaves a symbol non-flat and end with the fill that leaves it flat. Each trade SHALL record:
- symbol and direction;
- entry and exit times;
- quantity, average entry and average exit;
- gross P&L (sells minus buys), fees (sum of fill commissions) and net P&L (gross minus fees);
- initial risk (|average entry − stop_loss| × quantity) and R (net / initial risk).

A position open at the end SHALL be reported as an open trade, excluded from closed-trade metrics.

#### Scenario: Long trade with two exits
- **WHEN** 100 shares are bought at 5.00 (fee 1.00, stop 4.80), 50 are sold at 5.20 (fee 1.0150) and 50 at 5.00 (fee 1.0150)
- **THEN** gross is 10.00, fees 3.03, net 6.97, initial risk 20.00 and R 0.3485

#### Scenario: Short trade
- **WHEN** 37 shares are sold short at 5.20 and bought back at 5.50
- **THEN** gross is −11.10 and the direction is SHORT

#### Scenario: Open at the end
- **WHEN** the run ends with shares still held
- **THEN** that trade is listed as open and closed-trade counts exclude it

### Requirement: MAE and MFE come from the bars of the trade
MAE and MFE SHALL be measured per share against the average entry, from the high and low of the symbol's bars, from the entry fill's bar to the exit fill's bar, both included. The report SHALL say that they are approximate within a bar.

#### Scenario: Long excursions
- **WHEN** a long enters at 5.00 and the bars of the trade reach a low of 4.90 and a high of 5.30
- **THEN** MAE is 0.10 and MFE is 0.30

### Requirement: Metrics follow docs/validation.md
On closed trades the metrics SHALL include:
- gross P&L, fees and net P&L;
- count, winners, losers and break-even;
- win rate;
- profit factor (sum of positive nets / |sum of negative nets|);
- expectancy in USD and in R;
- average winner and average loser;
- max drawdown in USD and %;
- entries proposed, rejected and filled, and the fill ratio;
- turnover;
- a breakdown by direction, by symbol and by session day.

A ratio whose denominator is 0 SHALL be undefined (`None`) and SHALL be reported with its count.

#### Scenario: Profit factor
- **WHEN** closed nets are +30, +10 and −20
- **THEN** profit factor is 2, win rate is 2/3 and expectancy is 6.6667

#### Scenario: No losers
- **WHEN** every closed trade is positive
- **THEN** profit factor is undefined, not 0 or infinity

#### Scenario: Drawdown
- **WHEN** equity goes 3000 → 3050 → 3010 → 3060 → 2990
- **THEN** max drawdown is 70.00, which is 2.2876 % of the 3060 peak

### Requirement: The manifest identifies the run
The manifest SHALL record:
- run id, strategy id and version;
- dataset fingerprint, config hash, code commit and seed;
- fill and cost model names, calendar;
- the strategy config used, as validated (its parameters);
- `certified` with its reasons, including any reason the caller adds (for example a universe chosen in the lab).

A run SHALL NOT be certified when locates are assumed, costs are hypotheses, exploratory mode is on, or the caller gives a reason.

#### Scenario: Exploratory run
- **WHEN** shorts assume unlimited locates and costs are hypotheses
- **THEN** `certified` is false and both reasons are listed

#### Scenario: Config hash
- **WHEN** one cost assumption changes
- **THEN** the config hash changes

#### Scenario: Strategy config and added reasons
- **WHEN** a run is built with a stop offset of 0.02 and the reason "universe chosen in the lab, not point-in-time"
- **THEN** the manifest holds that stop offset and lists that reason last

### Requirement: Report files are byte-stable and never overwrite
`write_report` SHALL write `manifest.json`, `metrics.json`, `trades.csv`, `fills.csv`, `orders.csv`, `equity.csv` and `summary.md`, with:
- decimals as exact strings;
- UTC ISO-8601 times;
- sorted JSON keys;
- no wall-clock time.

`orders.csv` SHALL hold one row per order in submission order, with:
- client id, symbol, purpose, side, type;
- quantity, filled quantity, limit, stop and stop-loss prices;
- status, submission time, end time (`ended_at`, empty while working), origin and strategy.

If any target file exists, it SHALL write nothing and fail.

#### Scenario: Same run, same bytes
- **WHEN** the same result is written to two folders
- **THEN** every file is byte-identical

#### Scenario: Refuses to overwrite
- **WHEN** `metrics.json` already exists in the folder
- **THEN** the write fails and no file in the folder changes

#### Scenario: Orders are written
- **WHEN** a run has an entry and its attached stop
- **THEN** `orders.csv` has a header and two rows: the OPEN entry first, then the CLOSE stop

### Requirement: Results are split by session
`metrics.json` SHALL include `by_session`, with trades, winners and net per session (`PREMARKET`, `REGULAR`), assigned by the trade's entry time. A run with premarket enabled SHALL add the not-certified reason `premarket execution is a hypothesis` to its manifest.

#### Scenario: Mixed run
- **WHEN** a run has one trade entered at 08:10 ET and one at 10:00 ET
- **THEN** `by_session` has one trade under `PREMARKET` and one under `REGULAR`

#### Scenario: Regular-only run
- **WHEN** a run has premarket disabled
- **THEN** its manifest has no premarket reason, and `by_session` has only `REGULAR`

