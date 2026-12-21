"""Coverage of imported bars per symbol and New York trading day.

A gap is a missing regular-session bar. It is reported, never filled, and never
interpreted as a halt. Extended-hours gaps are not listed: sparse premarket and
after-hours trading is normal for small caps, so only their counts are reported.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from trading_bot_lab.domain.market_bar import MarketBar, Timeframe
from trading_bot_lab.market_data.calendar import NEW_YORK, MarketSession, UsEquityCalendar


@dataclass(frozen=True, slots=True)
class Gap:
    """Missing regular-session bars in [start, end), UTC."""

    start: datetime
    end: datetime


@dataclass(frozen=True, slots=True)
class DayCoverage:
    symbol: str
    trading_day: date
    first_open_at: datetime
    last_open_at: datetime
    premarket_bars: int
    regular_bars: int
    after_hours_bars: int
    expected_regular_bars: int
    gaps: tuple[Gap, ...]


@dataclass(frozen=True, slots=True)
class ImportReport:
    file_name: str
    sha256: str
    format: str
    timeframe: Timeframe
    availability_delay: timedelta
    rows_read: int
    bars_imported: int
    rows_quarantined: int
    out_of_order_rows: int
    feeds: tuple[str, ...]
    days: tuple[DayCoverage, ...]


def build_day_coverage(
    bars: Sequence[MarketBar], calendar: UsEquityCalendar
) -> tuple[DayCoverage, ...]:
    """Coverage per (symbol, trading day), sorted by symbol and day."""
    groups: dict[tuple[str, date], list[MarketBar]] = {}
    for bar in bars:
        groups.setdefault((bar.symbol, bar.open_at.astimezone(NEW_YORK).date()), []).append(bar)
    return tuple(
        _day_coverage(symbol, day, sorted(day_bars, key=lambda bar: bar.open_at), calendar)
        for (symbol, day), day_bars in sorted(groups.items())
    )


def _day_coverage(
    symbol: str, day: date, bars: list[MarketBar], calendar: UsEquityCalendar
) -> DayCoverage:
    sessions = [calendar.session_at(bar.open_at) for bar in bars]
    expected_grid = _regular_grid(day, bars[0].timeframe, calendar)
    present = {bar.open_at for bar in bars}
    return DayCoverage(
        symbol=symbol,
        trading_day=day,
        first_open_at=bars[0].open_at,
        last_open_at=bars[-1].open_at,
        premarket_bars=sessions.count(MarketSession.PREMARKET),
        regular_bars=sessions.count(MarketSession.REGULAR),
        after_hours_bars=sessions.count(MarketSession.AFTER_HOURS),
        expected_regular_bars=len(expected_grid),
        gaps=_merge_gaps(
            [instant for instant in expected_grid if instant not in present],
            bars[0].timeframe.duration,
        ),
    )


def _regular_grid(day: date, timeframe: Timeframe, calendar: UsEquityCalendar) -> list[datetime]:
    hours = calendar.regular_hours(day)
    if hours is None:
        return []
    step = timeframe.duration
    count = (hours.close_at - hours.open_at) // step
    return [hours.open_at + step * index for index in range(count)]


def _merge_gaps(missing: list[datetime], step: timedelta) -> tuple[Gap, ...]:
    gaps: list[Gap] = []
    for instant in missing:
        if gaps and gaps[-1].end == instant:
            gaps[-1] = Gap(start=gaps[-1].start, end=instant + step)
        else:
            gaps.append(Gap(start=instant, end=instant + step))
    return tuple(gaps)
