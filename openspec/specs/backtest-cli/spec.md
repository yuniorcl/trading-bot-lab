# backtest-cli Specification

## Purpose
One offline command that runs a configured strategy on stored 1-minute bars of a point-in-time watchlist, with the lab's risk limits and costs, and writes the run's report. Its dataset fingerprint covers both the bars and the universe.
## Requirements
### Requirement: One command runs a strategy on stored bars and writes the report
`python -m trading_bot_lab.backtest` SHALL take:
- a run id;
- a watchlist;
- a strategy config;
- a store;
- an output folder;
- a commit.

It SHALL:
- load the stored 1-minute SIP bars of every watchlist symbol-day;
- run the strategy with the lab's risk limits, hypothesis costs and short assumptions;
- write the report files to `<out>/<run_id>/`.

It SHALL NOT use the network.

#### Scenario: End-to-end run
- **WHEN** the command runs on a temporary store with one symbol-day and a watchlist that selects it
- **THEN** the six report files exist, and the manifest shows the strategy version, the commit and `certified` false

#### Scenario: Missing day
- **WHEN** the watchlist names a symbol-day that is not in the store
- **THEN** it is reported as missing and the run continues with the others

### Requirement: The dataset fingerprint covers bars and universe
The manifest's dataset fingerprint SHALL be the SHA-256 of the sorted bar fingerprints together with the watchlist SHA-256.

#### Scenario: Different watchlist
- **WHEN** the same bars run with a different watchlist file
- **THEN** the dataset fingerprint differs

