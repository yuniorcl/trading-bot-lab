## MODIFIED Requirements

### Requirement: Rules come from a validated, versioned config
The strategy SHALL read its parameters from `config/strategies/lower-high-short.yaml` through a model that refuses unknown fields and `null` rule parameters, and SHALL report the file's version as its own.

The config SHALL carry `premarket` (default `false`). With `false` the entry window SHALL start at or after 09:30 ET; with `true`, at or after 04:00 ET.

#### Scenario: Null rule refused
- **WHEN** `swing_confirmation_bars` is `null`
- **THEN** loading fails with a message naming the field

#### Scenario: Premarket window without premarket
- **WHEN** `premarket` is `false` and the entry window starts at 08:00
- **THEN** loading fails with a message naming `entry_window`
