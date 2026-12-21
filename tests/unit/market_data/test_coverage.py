import hashlib
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from tests.fixtures.bars import synthetic_bar
from tests.fixtures.csv import csv_row, write_csv
from trading_bot_lab.domain.market_bar import Timeframe
from trading_bot_lab.market_data.calendar import UsEquityCalendar
from trading_bot_lab.market_data.coverage import DayCoverage, Gap
from trading_bot_lab.market_data.csv_import import import_bar_csv

REGULAR_OPEN = datetime(2026, 3, 6, 14, 30, tzinfo=UTC)  # 09:30 ET (EST)
REGULAR_CLOSE = datetime(2026, 3, 6, 21, 0, tzinfo=UTC)  # 16:00 ET


def _minute(offset: int, start: datetime = REGULAR_OPEN) -> datetime:
    return start + timedelta(minutes=offset)


def _session_rows(
    count: int, *, start: datetime = REGULAR_OPEN, skip: frozenset[int] = frozenset()
) -> list[str]:
    return [
        csv_row(synthetic_bar(open_at=_minute(i, start))) for i in range(count) if i not in skip
    ]


def _only_day(path: Path, calendar: UsEquityCalendar) -> DayCoverage:
    days = import_bar_csv(path, calendar=calendar).report.days
    assert len(days) == 1
    return days[0]


def test_should_report_full_coverage_when_regular_session_is_complete(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    day = _only_day(write_csv(tmp_path, _session_rows(390)), calendar)

    assert (day.symbol, day.trading_day) == ("TEST", date(2026, 3, 6))
    assert (day.expected_regular_bars, day.regular_bars) == (390, 390)
    assert day.gaps == ()
    assert (day.first_open_at, day.last_open_at) == (REGULAR_OPEN, _minute(389))


def test_should_merge_consecutive_missing_minutes_into_one_gap(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    path = write_csv(tmp_path, _session_rows(390, skip=frozenset({30, 31})))

    result = import_bar_csv(path, calendar=calendar)

    day = result.report.days[0]
    assert day.regular_bars == 388
    assert day.gaps == (Gap(start=_minute(30), end=_minute(32)),)
    assert _minute(30) not in {bar.open_at for bar in result.bars}


def test_should_expect_shorter_session_when_early_close(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    early_close_open = datetime(2026, 11, 27, 14, 30, tzinfo=UTC)

    day = _only_day(write_csv(tmp_path, _session_rows(210, start=early_close_open)), calendar)

    assert (day.expected_regular_bars, day.regular_bars, day.gaps) == (210, 210, ())


def test_should_report_whole_regular_session_as_gap_when_only_premarket(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    premarket_0800 = datetime(2026, 3, 6, 13, 0, tzinfo=UTC)

    day = _only_day(write_csv(tmp_path, _session_rows(3, start=premarket_0800)), calendar)

    assert (day.premarket_bars, day.regular_bars, day.after_hours_bars) == (3, 0, 0)
    assert day.gaps == (Gap(start=REGULAR_OPEN, end=REGULAR_CLOSE),)


def test_should_count_bars_by_session(tmp_path: Path, calendar: UsEquityCalendar) -> None:
    rows = [
        *_session_rows(2, start=datetime(2026, 3, 6, 13, 0, tzinfo=UTC)),  # premarket
        *_session_rows(3),  # regular
        *_session_rows(1, start=REGULAR_CLOSE),  # after hours
    ]

    day = _only_day(write_csv(tmp_path, rows), calendar)

    assert (day.premarket_bars, day.regular_bars, day.after_hours_bars) == (2, 3, 1)


def test_should_expect_five_minute_grid_when_timeframe_is_5m(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    rows = [
        csv_row(synthetic_bar(timeframe=Timeframe.FIVE_MINUTES, open_at=_minute(5 * i)))
        for i in range(78)
        if i != 6
    ]

    day = _only_day(write_csv(tmp_path, rows), calendar)

    assert (day.expected_regular_bars, day.regular_bars) == (78, 77)
    assert day.gaps == (Gap(start=_minute(30), end=_minute(35)),)


def test_should_identify_input_when_reporting(tmp_path: Path, calendar: UsEquityCalendar) -> None:
    rows = [csv_row(synthetic_bar(open_at=_minute(i)), feed="IEX") for i in range(2)]
    path = write_csv(tmp_path, [*rows, rows[0], "bad,row"])

    report = import_bar_csv(path, calendar=calendar, availability_delay=timedelta(seconds=2)).report

    assert report.file_name == "bars.csv"
    assert report.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    assert report.format == "bar-csv/1"
    assert report.timeframe is Timeframe.ONE_MINUTE
    assert report.availability_delay == timedelta(seconds=2)
    assert report.feeds == ("IEX",)
    assert (report.rows_read, report.bars_imported, report.rows_quarantined) == (4, 2, 2)
    assert report.out_of_order_rows == 0
