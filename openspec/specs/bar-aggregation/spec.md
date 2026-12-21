# bar-aggregation Specification

## Purpose
Derive 5m bars from 1m bars without partial bars or lookahead: clock-aligned buckets, available only after the bucket closes, never past the known data end.
## Requirements
### Requirement: 5m bars are aggregated from 1m bars without partial bars
`aggregate_to_five_minutes(bars_1m, *, data_end, availability_delay)` SHALL group 1m bars of one symbol and feed into clock-aligned 5-minute buckets (`open_at` minute divisible by 5) and produce one 5m bar per bucket with at least one 1m bar:
- open of the first, close of the last, highest high, lowest low, summed volume;
- `close_at` = bucket start + 5 minutes; `available_at` = bucket `close_at` + `availability_delay`, never earlier, even if the last 1m bar closed before.

A bucket whose `close_at` is after `data_end` (the end of the known data) SHALL NOT be emitted, because later 1m bars may still belong to it. Missing 1m bars inside a bucket mean no trades and SHALL NOT be filled. Input mixing symbols, feeds or timeframes other than 1m SHALL be rejected.

#### Scenario: Full bucket
- **WHEN** 1m bars 14:30–14:34 UTC are aggregated
- **THEN** one 5m bar 14:30–14:35 has the first open, the last close, the max high, the min low and the volume sum

#### Scenario: Sparse bucket
- **WHEN** only the 14:32 1m bar exists in the bucket
- **THEN** one 5m bar 14:30–14:35 is produced from that bar alone

#### Scenario: Bucket not closed by the data
- **WHEN** 1m bars end at 14:33 and `data_end` is 14:34
- **THEN** no 5m bar for 14:30–14:35 is produced

#### Scenario: Availability waits for the bucket close
- **WHEN** the bucket's last 1m bar is 14:31 and the delay is zero
- **THEN** the 5m bar is available at 14:35, not 14:32

#### Scenario: Mixed symbols
- **WHEN** the input has bars of two symbols
- **THEN** aggregation is rejected

