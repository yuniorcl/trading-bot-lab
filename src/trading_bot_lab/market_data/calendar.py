"""US equity session calendar (NYSE) in UTC.

Wraps `exchange_calendars` so that pandas types never leave this module. Holidays,
early closes and ad-hoc closures come from the exchange calendar; DST comes from the
pinned `tzdata` database through `zoneinfo`.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum
from zoneinfo import ZoneInfo

import exchange_calendars

NEW_YORK = ZoneInfo("America/New_York")
EXCHANGE = "XNYS"
CALENDAR_START = date(2018, 1, 1)
PREMARKET_START_ET = time(4, 0)
REGULAR_OPEN_ET = time(9, 30)
AFTER_HOURS_END_ET = time(20, 0)


class MarketSession(StrEnum):
    PREMARKET = "PREMARKET"
    REGULAR = "REGULAR"
    AFTER_HOURS = "AFTER_HOURS"
    CLOSED = "CLOSED"


class CalendarError(ValueError):
    """The calendar cannot answer for this input. Callers must fail closed."""


@dataclass(frozen=True, slots=True)
class RegularHours:
    open_at: datetime
    close_at: datetime


class UsEquityCalendar:
    def __init__(self) -> None:
        self._calendar = exchange_calendars.get_calendar(EXCHANGE, start=CALENDAR_START.isoformat())
        self._first_day: date = self._calendar.first_session.date()
        self._last_day: date = self._calendar.last_session.date()

    def regular_hours(self, day: date) -> RegularHours | None:
        """Regular session open/close in UTC, or None if the exchange is closed."""
        self._ensure_covered(day)
        label = day.isoformat()
        if not self._calendar.is_session(label):
            return None
        return RegularHours(
            open_at=_to_utc_datetime(self._calendar.session_open(label)),
            close_at=_to_utc_datetime(self._calendar.session_close(label)),
        )

    def session_at(self, instant: datetime) -> MarketSession:
        """Classify a UTC instant; windows include their start and exclude their end."""
        if instant.tzinfo is None or instant.utcoffset() is None:
            raise CalendarError("instant must be timezone-aware")
        local = instant.astimezone(NEW_YORK)
        hours = self.regular_hours(local.date())
        if hours is None:
            return MarketSession.CLOSED

        premarket_start = datetime.combine(local.date(), PREMARKET_START_ET, NEW_YORK)
        after_hours_end = datetime.combine(local.date(), AFTER_HOURS_END_ET, NEW_YORK)
        if premarket_start <= instant < hours.open_at:
            return MarketSession.PREMARKET
        if hours.open_at <= instant < hours.close_at:
            return MarketSession.REGULAR
        if hours.close_at <= instant < after_hours_end:
            return MarketSession.AFTER_HOURS
        return MarketSession.CLOSED

    def _ensure_covered(self, day: date) -> None:
        if not self._first_day <= day <= self._last_day:
            raise CalendarError(
                f"{day.isoformat()} is outside the calendar coverage "
                f"{self._first_day.isoformat()}..{self._last_day.isoformat()}"
            )


def _to_utc_datetime(timestamp: object) -> datetime:
    """Convert an exchange_calendars (pandas) timestamp into a UTC datetime."""
    converted = getattr(timestamp, "to_pydatetime", None)
    value = converted() if callable(converted) else None
    if not isinstance(value, datetime) or value.utcoffset() != timedelta(0):
        raise CalendarError(f"unexpected timestamp from exchange calendar: {timestamp!r}")
    return value.astimezone(UTC)
