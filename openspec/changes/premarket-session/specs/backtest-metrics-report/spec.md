## ADDED Requirements

### Requirement: Results are split by session
`metrics.json` SHALL include `by_session`, with trades, winners and net per session (`PREMARKET`, `REGULAR`), assigned by the trade's entry time. A run with premarket enabled SHALL add the not-certified reason `premarket execution is a hypothesis` to its manifest.

#### Scenario: Mixed run
- **WHEN** a run has one trade entered at 08:10 ET and one at 10:00 ET
- **THEN** `by_session` has one trade under `PREMARKET` and one under `REGULAR`

#### Scenario: Regular-only run
- **WHEN** a run has premarket disabled
- **THEN** its manifest has no premarket reason, and `by_session` has only `REGULAR`
