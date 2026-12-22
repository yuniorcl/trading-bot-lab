## MODIFIED Requirements

### Requirement: Sessions, regular hours and expiry
Bars outside the regular session SHALL be skipped and counted, except premarket bars (04:00–09:30 ET) when the run has premarket enabled. After-hours bars SHALL always be skipped. On a new session day the runner SHALL:
- expire every working order;
- start a new ledger session;
- suspend the plans of positions still open.

#### Scenario: Premarket bar
- **WHEN** premarket is not enabled and a bar opens at 13:00 UTC in winter (08:00 ET)
- **THEN** it is skipped, counted, and the strategy is not called

#### Scenario: Premarket bar with premarket enabled
- **WHEN** premarket is enabled and a bar opens at 08:00 ET
- **THEN** the strategy is called with it, and the bar belongs to that day's session

#### Scenario: After-hours bar
- **WHEN** premarket is enabled and a bar opens at 16:30 ET
- **THEN** it is skipped and counted

#### Scenario: Next day
- **WHEN** an entry order is still working at the end of a day and the first bar of the next day arrives
- **THEN** the order is EXPIRED and the ledger session is the new day

## ADDED Requirements

### Requirement: Premarket execution is conservative
On premarket bars the runner SHALL:
- turn a MARKET order into a LIMIT at the decision bar's close plus the configured offset for a BUY (rounded up to a valid tick), or minus it for a SELL (rounded down);
- cancel an entry LIMIT created this way if the next bar does not fill it;
- never submit a STOP order;
- fill with the premarket spread, slippage and volume participation.

#### Scenario: Market entry becomes a marketable limit
- **WHEN** a SELL MARKET entry is decided on a premarket bar that closes at 4.00, with an offset of 50 bps
- **THEN** the order submitted is a SELL LIMIT at 3.98

#### Scenario: Unfilled premarket entry is cancelled
- **WHEN** that SELL LIMIT at 3.98 is not reached by the next bar
- **THEN** it is CANCELLED and no position opens

#### Scenario: Premarket costs
- **WHEN** a premarket fill and a regular fill happen at the same price and quantity
- **THEN** the premarket one carries the higher premarket slippage and may use at most the premarket share of the bar's volume

### Requirement: Premarket protective stop is mental
In premarket, the stop of an open position SHALL trigger when a bar reaches it (high ≥ stop for a short, low ≤ stop for a long), including the entry bar. From the next bar, a CLOSE marketable LIMIT for the open quantity SHALL be working, re-priced at each bar's close until the position is flat. On the first regular bar the native STOP SHALL be attached; a stop already triggered SHALL close at MARKET.

#### Scenario: Stop reached in premarket
- **WHEN** a short with stop 4.20 is open and a premarket bar has a high of 4.25
- **THEN** no STOP fill happens on that bar, and a BUY LIMIT close at the bar's close plus the offset works from the next bar

#### Scenario: Loss beyond 1R
- **WHEN** the next bar opens far above the limit and the close does not fill
- **THEN** the close is re-priced on the following bar, and the trade can end below −1R

#### Scenario: Handover at the open
- **WHEN** a short opened in premarket is still open, with its stop not triggered, at the 09:30 bar
- **THEN** a native STOP at the plan's stop is attached on that bar
