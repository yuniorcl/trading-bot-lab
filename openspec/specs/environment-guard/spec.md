# environment-guard Specification

## Purpose
Guarantee that the lab can only run in simulated environments (no LIVE, no implicit PAPER) and that the test suite never reaches the network.

## Requirements
### Requirement: Only simulated environments exist
The system SHALL define exactly three execution environments: `BACKTEST`, `REPLAY` and `PAPER`. There SHALL be no `LIVE` member or any other real-money environment in the executable code. Any other value, including `LIVE` in any letter case, SHALL be rejected when configuration is loaded.

#### Scenario: LIVE is rejected
- **WHEN** `settings.yaml` sets `environment: LIVE` (or `live`)
- **THEN** loading fails with a `ConfigError` stating that only BACKTEST, REPLAY and PAPER are allowed

#### Scenario: LIVE cannot be whitelisted
- **WHEN** `settings.yaml` lists `LIVE` in `allowed_environments`
- **THEN** loading fails with a `ConfigError`

#### Scenario: Enum has no live member
- **WHEN** the members of `Environment` are listed
- **THEN** they are exactly `BACKTEST`, `REPLAY` and `PAPER`

### Requirement: Selected environment must be allowed and explicit
The selected `environment` SHALL be one of `allowed_environments`. `PAPER` SHALL be rejected unless `paper.enabled` is `true`. There is no fallback to another environment when validation fails.

#### Scenario: Environment not in allow-list
- **WHEN** `environment` is `REPLAY` and `allowed_environments` is `[BACKTEST]`
- **THEN** loading fails with a `ConfigError`

#### Scenario: PAPER without explicit enablement
- **WHEN** `environment` is `PAPER` and `paper.enabled` is `false`
- **THEN** loading fails with a `ConfigError`, and BACKTEST is not selected instead

### Requirement: Test suite cannot reach the network
Every test SHALL run with outbound network connections blocked by default. An attempted connection SHALL fail immediately with a `NetworkAccessBlockedError` and SHALL NOT be retried or silently ignored.

#### Scenario: Test tries to open a connection
- **WHEN** a test calls `socket.create_connection` to any host
- **THEN** `NetworkAccessBlockedError` is raised

