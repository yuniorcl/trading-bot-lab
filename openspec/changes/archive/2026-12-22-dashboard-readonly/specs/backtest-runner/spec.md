## MODIFIED Requirements

### Requirement: Result trace and determinism
`BacktestResult` SHALL hold:
- every order;
- every fill;
- every assessment;
- one equity point per processed bar (time, realized net total and unrealized P&L at the close);
- the final snapshot;
- the count of skipped bars;
- the count of entries proposed (by the strategy or manually);
- the time each terminal order ended: the bar close of its last fill, or the virtual time of its cancellation or expiry.

Running the same inputs twice SHALL give equal results.

#### Scenario: Same run twice
- **WHEN** the same bars, strategy and configuration run twice
- **THEN** both results are equal

#### Scenario: Proposals are counted
- **WHEN** the strategy proposes one entry and risk allows it
- **THEN** the result counts 1 proposed entry and the run has 1 entry order

#### Scenario: End times
- **WHEN** an entry fills on the bar closing at 14:32 UTC and its stop is replaced at 14:33 UTC
- **THEN** the entry ended at 14:32 and the stop at 14:33
