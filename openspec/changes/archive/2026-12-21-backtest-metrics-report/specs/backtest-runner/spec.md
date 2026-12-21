## MODIFIED Requirements

### Requirement: Result trace and determinism
`BacktestResult` SHALL hold:
- every order;
- every fill;
- every assessment;
- one equity point per processed bar (time, realized net total and unrealized P&L at the close);
- the final snapshot;
- the count of skipped bars;
- the count of entries the strategy proposed.

Running the same inputs twice SHALL give equal results.

#### Scenario: Same run twice
- **WHEN** the same bars, strategy and configuration run twice
- **THEN** both results are equal

#### Scenario: Proposals are counted
- **WHEN** the strategy proposes one entry and risk allows it
- **THEN** the result counts 1 proposed entry and the run has 1 entry order
