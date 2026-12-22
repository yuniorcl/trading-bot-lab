## MODIFIED Requirements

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
