## MODIFIED Requirements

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
