## MODIFIED Requirements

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
