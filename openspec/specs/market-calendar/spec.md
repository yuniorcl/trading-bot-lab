# market-calendar Specification

## Purpose
Classify UTC instants into US equity sessions using the NYSE calendar (DST, holidays, early closes), failing closed outside its coverage.

## Requirements
### Requirement: Instants are classified into US equity sessions
`UsEquityCalendar.session_at(instant)` SHALL return one of `PREMARKET`, `REGULAR`, `AFTER_HOURS` or `CLOSED` for a UTC timezone-aware instant, based on the NYSE (XNYS) calendar in America/New_York local time:
- `PREMARKET`: 04:00 ≤ t < regular open, on a trading day.
- `REGULAR`: regular open ≤ t < regular close (09:30–16:00 ET, or the early close).
- `AFTER_HOURS`: regular close ≤ t < 20:00, on a trading day.
- `CLOSED`: anything else, including weekends and holidays.

Windows include their start and exclude their end.

#### Scenario: Regular open in winter (EST)
- **WHEN** the instant is 2026-03-06 14:30:00 UTC (09:30 EST)
- **THEN** the session is `REGULAR`

#### Scenario: Regular open after the DST change (EDT)
- **WHEN** the instant is 2026-03-09 13:30:00 UTC (09:30 EDT, the first trading day after DST starts on 2026-03-08)
- **THEN** the session is `REGULAR`

#### Scenario: Same UTC time is premarket in summer time
- **WHEN** the instant is 2026-03-09 13:29:59 UTC (09:29:59 EDT)
- **THEN** the session is `PREMARKET`

#### Scenario: DST end
- **WHEN** the instant is 2026-11-02 14:30:00 UTC (09:30 EST, the first trading day after DST ends on 2026-11-01)
- **THEN** the session is `REGULAR`, and 2026-11-02 14:29:59 UTC is `PREMARKET`

#### Scenario: Boundaries
- **WHEN** the instant is 16:00:00 ET on a normal trading day
- **THEN** the session is `AFTER_HOURS`, 03:59:59 ET is `CLOSED` and 20:00:00 ET is `CLOSED`

#### Scenario: Weekend
- **WHEN** the instant is on Saturday 2026-03-07 at 10:00 ET
- **THEN** the session is `CLOSED`

### Requirement: Holidays and early closes come from the exchange calendar
The calendar SHALL treat NYSE holidays as `CLOSED` for the whole day and SHALL use the exchange's early-close time as the regular close. `UsEquityCalendar.regular_hours(day)` SHALL return the regular open and close as UTC instants for a trading day, and SHALL return none for a non-trading day.

#### Scenario: Holiday
- **WHEN** the instant is 2026-12-25 at 10:00 ET
- **THEN** the session is `CLOSED` and `regular_hours(2026-12-25)` returns none

#### Scenario: Early close
- **WHEN** the day is 2026-11-27 (the day after Thanksgiving, early close at 13:00 ET)
- **THEN** `regular_hours` closes at 18:00 UTC, 13:30 ET is `AFTER_HOURS` and 12:59 ET is `REGULAR`

### Requirement: Calendar fails closed
The calendar SHALL raise `CalendarError` for a naive instant or a date outside the range the exchange calendar covers. It SHALL NOT guess the session for those inputs.

#### Scenario: Naive instant
- **WHEN** `session_at` receives a naive datetime
- **THEN** `CalendarError` is raised

#### Scenario: Out of coverage
- **WHEN** `session_at` receives an instant in a year the calendar does not cover
- **THEN** `CalendarError` is raised naming the covered range

