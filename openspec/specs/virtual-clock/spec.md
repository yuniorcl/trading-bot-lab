# virtual-clock Specification

## Purpose
Give simulations a monotonic UTC clock and a deterministic event order so the same inputs always replay the same way.
## Requirements
### Requirement: Virtual clock only moves forward
`VirtualClock` SHALL start at a given UTC instant. `now()` SHALL return the current instant, and `advance_to(t)` SHALL move the clock to `t`. Moving to the same instant SHALL be a no-op. Moving backwards and non-UTC instants SHALL fail.

#### Scenario: Advance
- **WHEN** a clock at 14:30 UTC advances to 14:31 UTC
- **THEN** `now()` is 14:31 UTC

#### Scenario: Going back in time
- **WHEN** a clock at 14:31 UTC is asked to advance to 14:30 UTC
- **THEN** it fails and `now()` stays 14:31 UTC

### Requirement: Event queue delivers events deterministically
`EventQueue` SHALL schedule payloads at UTC instants and deliver them in instant order, with events at the same instant delivered in scheduling order. Delivering an event SHALL advance the queue's clock to the event's instant. An event scheduled before the clock's current instant SHALL be refused. An event scheduled while others are being processed SHALL take its place in the same order.

#### Scenario: Time order with ties in insertion order
- **WHEN** events A at 14:32, B at 14:31 and C at 14:31 are scheduled in that order
- **THEN** they are delivered as B, C, A, and the clock reads 14:31, 14:31, then 14:32

#### Scenario: Event in the past
- **WHEN** the clock is at 14:32 and an event is scheduled at 14:31
- **THEN** scheduling fails

#### Scenario: Event scheduled during processing
- **WHEN** after delivering an event at 14:31 a new event is scheduled at 14:31 and another at 14:33, while one at 14:32 is pending
- **THEN** delivery continues as the new 14:31 event, then 14:32, then 14:33

#### Scenario: Same input, same order
- **WHEN** the same events are scheduled in the same order twice
- **THEN** both runs deliver them in the same order

