# lower-high-short Specification

## Purpose
Lower High SHORT v0.1.0: swing highs confirmed without future bars, entry on the first close below the support of a lower high, price, VWAP, time-window and watchlist filters, one trade per symbol and day, and a hybrid exit plan, all read from a validated, versioned config.
## Requirements
### Requirement: Swing highs are confirmed without future bars
A bar SHALL be a swing high when its high is strictly above the highs of the 2 bars before and the 2 bars after it. It SHALL be confirmed only once the 2nd bar after it is in the history. Only the current New York day's bars SHALL count.

#### Scenario: Confirmation timing
- **WHEN** bar 3 has the highest high of bars 1–5
- **THEN** it is not a swing while the history ends at bar 4, and it is one when bar 5 arrives

#### Scenario: Tie
- **WHEN** bar 3's high equals bar 4's high
- **THEN** bar 3 is not a swing high

### Requirement: Entry on a close below the support of a lower high
A setup SHALL exist when the latest confirmed swing high `H2` is below the previous one `H1`. Its support SHALL be the lowest low strictly between them.

The strategy SHALL propose one SELL MARKET entry on the first bar after `H2` is confirmed whose close is below the support, with:
- stop at `H2 + 0.01`, rounded up to the minimum price increment ($0.01 from $1.00, $0.0001 below), because raw prints can be sub-penny;
- targets 1R × 0.5 and 2R × 0.5;
- breakeven at entry;
- exit at 15:45 ET.

The setup SHALL be void if a bar trades at or above the stop before the trigger.

#### Scenario: Triggered short
- **WHEN** `H1` = 6.00, `H2` = 5.80, the support between them is 5.50, and a later bar closes at 5.45 below the session VWAP at 09:40 ET
- **THEN** a SELL MARKET is proposed with stop 5.81, targets (1R, 0.5) and (2R, 0.5), breakeven, and `exit_by` 15:45 ET

#### Scenario: Sub-penny lower high
- **WHEN** `H2` = 5.7992
- **THEN** the stop is 5.81, not 5.8092

#### Scenario: Invalidated setup
- **WHEN** after `H2` = 5.80 a bar reaches 5.81 before any close below the support
- **THEN** no entry is proposed for that setup

#### Scenario: No lookahead
- **WHEN** the same day is replayed with an extra bar appended at the end
- **THEN** every proposal on the earlier bars is unchanged

### Requirement: Filters at the trigger bar
A proposal SHALL require all of:
- close between 0.50 and 8.00;
- close below the session VWAP of today's regular bars;
- the bar available between 09:35 and 15:30 ET;
- the symbol eligible in the watchlist at that time;
- no earlier proposal for that symbol that day.

#### Scenario: Above VWAP
- **WHEN** the trigger bar closes above the session VWAP
- **THEN** no entry is proposed

#### Scenario: Selected later
- **WHEN** the watchlist selected the symbol at 11:00 ET and the trigger is at 10:30 ET
- **THEN** no entry is proposed

#### Scenario: One trade per day
- **WHEN** a second setup triggers after the first entry that day
- **THEN** no second entry is proposed

### Requirement: Rules come from a validated, versioned config
The strategy SHALL read its parameters from `config/strategies/lower-high-short.yaml` through a model that refuses unknown fields and `null` rule parameters, and SHALL report the file's version as its own.

The config SHALL carry `premarket` (default `false`). With `false` the entry window SHALL start at or after 09:30 ET; with `true`, at or after 04:00 ET.

#### Scenario: Null rule refused
- **WHEN** `swing_confirmation_bars` is `null`
- **THEN** loading fails with a message naming the field

#### Scenario: Premarket window without premarket
- **WHEN** `premarket` is `false` and the entry window starts at 08:00
- **THEN** loading fails with a message naming `entry_window`

