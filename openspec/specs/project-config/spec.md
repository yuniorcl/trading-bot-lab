# project-config Specification

## Purpose
Load the lab configuration (`settings.yaml`, `risk.yaml`, `backtest.yaml`) into typed, immutable models that fail closed on any invalid input and keep money values exact.
## Requirements
### Requirement: Lab configuration loads into typed immutable models
The system SHALL load `settings.yaml`, `risk.yaml` and `backtest.yaml` from a given configuration directory into a single immutable `LabConfig` object composed of `Settings`, `RiskConfig` and `BacktestConfig`. Loaded models SHALL NOT be mutable after creation.

#### Scenario: Repository configuration loads
- **WHEN** the loader reads the repository `config/` directory
- **THEN** it returns a `LabConfig` whose `settings.environment` is `BACKTEST`, `risk.max_concurrent_symbols` is 2 and `backtest.seed` is 42

#### Scenario: Loaded configuration cannot be modified
- **WHEN** code tries to assign a new value to a field of a loaded model
- **THEN** a validation error is raised and the value is unchanged

### Requirement: Invalid configuration is rejected with a precise error
The loader SHALL fail with a `ConfigError` that names the file and the offending field when a file is missing, is not valid YAML, contains an unknown field, misses a required field, or has a value of the wrong type or out of range. The system SHALL NOT fall back to defaults for a rejected file.

#### Scenario: Unknown field
- **WHEN** `risk.yaml` contains a field not defined in the model (for example a typo `max_risk_per_trde`)
- **THEN** loading fails with a `ConfigError` naming `risk.yaml` and the unknown field

#### Scenario: Missing file
- **WHEN** `backtest.yaml` does not exist in the configuration directory
- **THEN** loading fails with a `ConfigError` naming `backtest.yaml`

#### Scenario: Out-of-range value
- **WHEN** `risk.yaml` sets `max_concurrent_symbols` to 0 or a negative money amount
- **THEN** loading fails with a `ConfigError` naming the field

#### Scenario: Unsupported schema version
- **WHEN** a file declares a `schema_version` other than 1
- **THEN** loading fails with a `ConfigError` naming the file

### Requirement: Money values are exact decimals
Monetary and ratio values (equity, risk, limits, prices, cost estimates, profit factor targets) SHALL be parsed as `Decimal`. The loader SHALL reject unquoted YAML floats for these fields, because a float may already have lost precision; strings and integers are accepted.

#### Scenario: Quoted amount parses as Decimal
- **WHEN** `risk.yaml` sets `max_risk_per_trade: "15.00"`
- **THEN** the loaded value is `Decimal("15.00")`

#### Scenario: Float amount is rejected
- **WHEN** `risk.yaml` sets `max_risk_per_trade: 15.1`
- **THEN** loading fails with a `ConfigError` naming `max_risk_per_trade`

#### Scenario: Unknown cost stays unknown
- **WHEN** a cost field in `backtest.yaml` is `null`
- **THEN** the loaded value is `None` and no default is invented

### Requirement: Premarket execution assumptions are validated
`config/backtest.yaml` SHALL have a `premarket` block with spread, adverse slippage and marketable-limit offset in bps (non-negative decimals), and a volume participation in (0, 100]. A `null` value SHALL be allowed in the file, but SHALL block any run with premarket enabled.

#### Scenario: Unknown premarket cost
- **WHEN** `premarket.adverse_slippage_bps` is `null` and a strategy with premarket enabled is run
- **THEN** the run fails before processing bars, naming the field

