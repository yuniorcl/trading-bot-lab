from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import pytest

from trading_bot_lab.market_data.calendar import (
    CalendarError,
    MarketSession,
    RegularHours,
    UsEquityCalendar,
)

NEW_YORK = ZoneInfo("America/New_York")


@pytest.fixture(scope="module")
def calendar() -> UsEquityCalendar:
    return UsEquityCalendar()


def _utc(year: int, month: int, day: int, hour: int, minute: int, second: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, second, tzinfo=UTC)


def _et(year: int, month: int, day: int, hour: int, minute: int, second: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, second, tzinfo=NEW_YORK).astimezone(UTC)


# --- DST, holidays and early closes (spike against real 2026 dates) -----------------


def test_should_classify_regular_when_open_in_winter(calendar: UsEquityCalendar) -> None:
    assert calendar.session_at(_utc(2026, 3, 6, 14, 30)) is MarketSession.REGULAR


def test_should_classify_regular_when_open_after_dst_starts(calendar: UsEquityCalendar) -> None:
    assert calendar.session_at(_utc(2026, 3, 9, 13, 30)) is MarketSession.REGULAR


def test_should_classify_premarket_when_one_second_before_open_in_summer_time(
    calendar: UsEquityCalendar,
) -> None:
    assert calendar.session_at(_utc(2026, 3, 9, 13, 29, 59)) is MarketSession.PREMARKET


def test_should_classify_regular_when_open_after_dst_ends(calendar: UsEquityCalendar) -> None:
    assert calendar.session_at(_utc(2026, 11, 2, 14, 30)) is MarketSession.REGULAR
    assert calendar.session_at(_utc(2026, 11, 2, 14, 29, 59)) is MarketSession.PREMARKET


def test_should_be_closed_all_day_when_holiday(calendar: UsEquityCalendar) -> None:
    assert calendar.session_at(_et(2026, 12, 25, 10, 0)) is MarketSession.CLOSED
    assert calendar.session_at(_et(2026, 12, 25, 5, 0)) is MarketSession.CLOSED
    assert calendar.regular_hours(date(2026, 12, 25)) is None


def test_should_close_regular_session_early_when_early_close_day(
    calendar: UsEquityCalendar,
) -> None:
    assert calendar.regular_hours(date(2026, 11, 27)) == RegularHours(
        open_at=_utc(2026, 11, 27, 14, 30), close_at=_utc(2026, 11, 27, 18, 0)
    )
    assert calendar.session_at(_et(2026, 11, 27, 12, 59)) is MarketSession.REGULAR
    assert calendar.session_at(_et(2026, 11, 27, 13, 30)) is MarketSession.AFTER_HOURS


def test_should_return_regular_hours_in_utc_when_normal_trading_day(
    calendar: UsEquityCalendar,
) -> None:
    assert calendar.regular_hours(date(2026, 3, 6)) == RegularHours(
        open_at=_utc(2026, 3, 6, 14, 30), close_at=_utc(2026, 3, 6, 21, 0)
    )


# --- Window boundaries and failure modes --------------------------------------------


@pytest.mark.parametrize(
    ("et_time", "expected"),
    [
        ((3, 59, 59), MarketSession.CLOSED),
        ((4, 0, 0), MarketSession.PREMARKET),
        ((9, 29, 59), MarketSession.PREMARKET),
        ((9, 30, 0), MarketSession.REGULAR),
        ((15, 59, 59), MarketSession.REGULAR),
        ((16, 0, 0), MarketSession.AFTER_HOURS),
        ((19, 59, 59), MarketSession.AFTER_HOURS),
        ((20, 0, 0), MarketSession.CLOSED),
    ],
)
def test_should_include_start_and_exclude_end_when_classifying_window_boundaries(
    calendar: UsEquityCalendar, et_time: tuple[int, int, int], expected: MarketSession
) -> None:
    hour, minute, second = et_time

    assert calendar.session_at(_et(2026, 3, 6, hour, minute, second)) is expected


def test_should_be_closed_when_weekend(calendar: UsEquityCalendar) -> None:
    assert calendar.session_at(_et(2026, 3, 7, 10, 0)) is MarketSession.CLOSED
    assert calendar.regular_hours(date(2026, 3, 7)) is None


def test_should_reject_instant_when_naive(calendar: UsEquityCalendar) -> None:
    with pytest.raises(CalendarError, match="timezone-aware"):
        calendar.session_at(datetime(2026, 3, 6, 14, 30))


@pytest.mark.parametrize("year", [2017, 2030])
def test_should_reject_instant_when_outside_calendar_coverage(
    calendar: UsEquityCalendar, year: int
) -> None:
    with pytest.raises(CalendarError, match="outside the calendar coverage"):
        calendar.session_at(_utc(year, 6, 1, 15, 0))
