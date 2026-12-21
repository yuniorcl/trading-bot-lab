# cost-model Specification

## Purpose
Costs approved by the user as hypotheses (or taken from a broker's fee schedule) turned into the estimate risk uses. Spread is folded into adverse slippage, the locate is a percentage of the price, and short availability is assumed only in exploratory configurations. Unknown costs fail closed.
## Requirements
### Requirement: Cost configuration declares its basis
`backtest.yaml` costs SHALL have:
- `basis`, either `hypothesis` or `broker_schedule`;
- non-negative Decimal-or-null amounts for `commission_per_share`, `min_commission_per_order`, `regulatory_fee_per_share_sold`, `spread_estimate_bps`, `adverse_slippage_bps` and `locate_cost_bps`;
- `max_volume_participation_pct` in (0, 100] or null.

An unknown field, including the old `regulatory_fees_model` and `locate_cost_per_share`, SHALL be refused.

#### Scenario: Approved hypothesis costs load
- **WHEN** the repository `config/backtest.yaml` is loaded
- **THEN** the costs have basis `hypothesis` with commission 0.005, minimum 1.00, regulatory fee 0.0003, spread 40 bps, slippage 10 bps and locate 100 bps, and locates are assumed available in an exploratory configuration

#### Scenario: Missing basis
- **WHEN** costs have no `basis`, or a value other than `hypothesis` or `broker_schedule`
- **THEN** the configuration is refused

### Requirement: Costs convert to the risk estimate
`cost_estimate(costs)` SHALL return a `CostEstimate` with:
- the same commission, minimum and regulatory fee;
- adverse slippage = `spread_estimate_bps / 2 + adverse_slippage_bps`;
- the locate in bps, or `None`.

It SHALL return `None` when commission, minimum, regulatory fee, spread or slippage is unknown.

#### Scenario: Spread folded into slippage
- **WHEN** spread is 40 bps and slippage is 10 bps
- **THEN** the estimate's adverse slippage is 30 bps, and at 5.25 it is 0.01575 per share

#### Scenario: Unknown cost
- **WHEN** any of the five required amounts is null
- **THEN** `cost_estimate` returns `None`

#### Scenario: Unknown locate
- **WHEN** only `locate_cost_bps` is null
- **THEN** an estimate is returned with no locate cost, so longs can be sized and shorts are still refused by risk

### Requirement: Locate cost is a percentage of the price
`CostEstimate.locate(price)` SHALL be `price × locate_cost_bps / 10000`. For a short entry, the risk policy SHALL add `locate(entry price)` once to the per-share risk. A null `locate_cost_bps` SHALL keep shorts rejected ("locate cost is unknown").

#### Scenario: One percent locate
- **WHEN** `locate_cost_bps` is 100 and the price is 5.25
- **THEN** the locate is 0.0525 per share

### Requirement: Assumed short availability is explicit and exploratory
`short_availability(short)` SHALL return `AVAILABLE` when `assume_unlimited_locates` is true, and `UNKNOWN` otherwise. A configuration with `assume_unlimited_locates: true` and `exploratory_scenarios_enabled: false` SHALL be refused.

#### Scenario: Assumed locates
- **WHEN** the repository configuration is loaded
- **THEN** short availability is `AVAILABLE` and the configuration is exploratory

#### Scenario: Assumed locates in a certifiable configuration
- **WHEN** locates are assumed but exploratory scenarios are disabled
- **THEN** the configuration is refused

### Requirement: Approved costs allow sizing
With the repository costs, the risk policy SHALL authorise a positive quantity for a valid long entry within the limits.

#### Scenario: Worked example
- **WHEN** a long LIMIT at 5.25 with stop 5.00 is evaluated on an empty snapshot with equity 3000, using the repository costs
- **THEN** the decision is ALLOW for 44 shares with a per-share risk of 0.29105

#### Scenario: Worked short example
- **WHEN** a short LIMIT at 5.25 with stop 5.50 is evaluated the same way, with the repository short availability
- **THEN** the decision is ALLOW for 37 shares with a per-share risk of 0.34505

