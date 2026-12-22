## ADDED Requirements

### Requirement: Premarket execution assumptions are validated
`config/backtest.yaml` SHALL have a `premarket` block with spread, adverse slippage and marketable-limit offset in bps (non-negative decimals), and a volume participation in (0, 100]. A `null` value SHALL be allowed in the file, but SHALL block any run with premarket enabled.

#### Scenario: Unknown premarket cost
- **WHEN** `premarket.adverse_slippage_bps` is `null` and a strategy with premarket enabled is run
- **THEN** the run fails before processing bars, naming the field
