from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from tests.fixtures.bars import synthetic_bar
from tests.fixtures.csv import HEADER_LINE, csv_row, write_csv
from trading_bot_lab.domain.market_bar import Timeframe
from trading_bot_lab.market_data.calendar import UsEquityCalendar
from trading_bot_lab.market_data.csv_import import BarFileError, ImportResult, import_bar_csv

OPEN_0930 = datetime(2026, 3, 6, 14, 30, tzinfo=UTC)  # 09:30 ET


def _minute(offset: int) -> datetime:
    return OPEN_0930 + timedelta(minutes=offset)


def _rows(count: int, start: int = 0) -> list[str]:
    return [csv_row(synthetic_bar(open_at=_minute(start + i))) for i in range(count)]


def _import(path: Path, calendar: UsEquityCalendar, **kwargs: object) -> ImportResult:
    return import_bar_csv(path, calendar=calendar, **kwargs)  # type: ignore[arg-type]


# --- File-level validation --------------------------------------------------------------


def test_should_import_every_row_when_file_is_valid(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    path = write_csv(tmp_path, _rows(3))

    result = _import(path, calendar)

    assert [bar.open_at for bar in result.bars] == [_minute(0), _minute(1), _minute(2)]
    assert result.bars[0].close == Decimal("2.20")
    assert result.quarantined == ()


@pytest.mark.parametrize(
    "header",
    [
        "symbol,timeframe,open_at_utc,open,low,high,close,volume,feed",  # reordered
        "symbol,timeframe,open_at_utc,open,high,low,close,volume",  # missing feed
        "",  # no header
    ],
)
def test_should_reject_file_when_header_is_not_canonical(
    tmp_path: Path, calendar: UsEquityCalendar, header: str
) -> None:
    path = write_csv(tmp_path, _rows(1), header=header)

    with pytest.raises(BarFileError, match="header"):
        _import(path, calendar)


def test_should_reject_file_when_timeframes_are_mixed(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    five_minute = csv_row(synthetic_bar(timeframe=Timeframe.FIVE_MINUTES, open_at=_minute(5)))
    path = write_csv(tmp_path, [*_rows(1), five_minute])

    with pytest.raises(BarFileError, match="timeframe"):
        _import(path, calendar)


def test_should_reject_file_when_it_has_no_data_rows(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    path = write_csv(tmp_path, [])

    with pytest.raises(BarFileError, match="no data rows"):
        _import(path, calendar)


def test_should_reject_file_when_it_is_not_utf8(tmp_path: Path, calendar: UsEquityCalendar) -> None:
    path = tmp_path / "latin1.csv"
    path.write_bytes((HEADER_LINE + "\nCAFÉ,1m\n").encode("latin-1"))

    with pytest.raises(BarFileError, match="UTF-8"):
        _import(path, calendar)


# --- Row parsing and quarantine -----------------------------------------------------------

_VALID_FIELDS = {
    "symbol": "ABCD",
    "timeframe": "1m",
    "open_at_utc": "2026-03-06T14:31:00+00:00",
    "open": "2.10",
    "high": "2.25",
    "low": "2.05",
    "close": "2.20",
    "volume": "15000",
    "feed": "SYNTHETIC",
}


def _row(**overrides: str) -> str:
    return ",".join({**_VALID_FIELDS, **overrides}.values())


@pytest.mark.parametrize(
    ("overrides", "reason_fragment"),
    [
        ({"high": "abc"}, "high"),
        ({"close": "NaN"}, "close"),
        ({"open": ""}, "open"),
        ({"low": "2_05"}, "low"),
        ({"close": "2.2E+0"}, "close"),
        ({"open": "+2.10"}, "open"),
        ({"high": " 2.25"}, "high"),
        ({"open_at_utc": "2026-03-06T14:31:00"}, "open_at_utc"),
        ({"open_at_utc": "2026-03-06T09:31:00-05:00"}, "open_at_utc"),
        ({"open_at_utc": "not-a-date"}, "open_at_utc"),
        ({"volume": "1500.5"}, "volume"),
        ({"volume": "-1"}, "volume"),
        ({"volume": "1²"}, "volume"),
        ({"high": "2.15"}, "OHLC inconsistent"),
        ({"symbol": "abcd"}, "symbol"),
    ],
)
def test_should_quarantine_row_when_value_is_invalid(
    tmp_path: Path,
    calendar: UsEquityCalendar,
    overrides: dict[str, str],
    reason_fragment: str,
) -> None:
    bad_row = _row(**overrides)
    path = write_csv(tmp_path, [*_rows(1), bad_row])

    result = _import(path, calendar)

    assert [bar.open_at for bar in result.bars] == [_minute(0)]
    assert len(result.quarantined) == 1
    quarantined = result.quarantined[0]
    assert quarantined.line == 3
    assert reason_fragment in quarantined.reason
    assert quarantined.raw == bad_row


def test_should_quarantine_row_when_column_count_is_wrong(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    path = write_csv(tmp_path, [*_rows(1), "ABCD,1m,2026-03-06T14:31:00+00:00,2.10"])

    result = _import(path, calendar)

    assert len(result.bars) == 1
    assert "9 columns" in result.quarantined[0].reason


def test_should_shift_availability_when_delay_is_given(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    path = write_csv(tmp_path, _rows(1))

    result = _import(path, calendar, availability_delay=timedelta(seconds=2))

    bar = result.bars[0]
    assert bar.available_at == bar.close_at + timedelta(seconds=2)


# --- Duplicates, sessions and ordering ------------------------------------------------------


def test_should_keep_first_and_quarantine_rest_when_rows_are_exact_duplicates(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    row = _rows(1)[0]
    path = write_csv(tmp_path, [row, row])

    result = _import(path, calendar)

    assert len(result.bars) == 1
    assert [(q.line, q.reason) for q in result.quarantined] == [(3, "duplicate")]


def test_should_quarantine_all_rows_when_duplicates_conflict(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    first = _row()
    conflicting = _row(close="2.15")
    path = write_csv(tmp_path, [*_rows(1), first, conflicting])

    result = _import(path, calendar)

    assert [bar.open_at for bar in result.bars] == [_minute(0)]
    assert [(q.line, q.reason) for q in result.quarantined] == [
        (3, "conflicting duplicate"),
        (4, "conflicting duplicate"),
    ]


@pytest.mark.parametrize(
    "open_at_utc",
    [
        "2026-12-25T15:00:00+00:00",  # Christmas
        "2026-03-07T15:00:00+00:00",  # Saturday
        "2026-03-06T02:00:00+00:00",  # 21:00 ET the previous evening
    ],
)
def test_should_quarantine_row_when_outside_trading_session(
    tmp_path: Path, calendar: UsEquityCalendar, open_at_utc: str
) -> None:
    path = write_csv(tmp_path, [*_rows(1), _row(open_at_utc=open_at_utc)])

    result = _import(path, calendar)

    assert len(result.bars) == 1
    assert result.quarantined[0].reason == "outside trading session"


def test_should_quarantine_row_when_outside_calendar_coverage(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    path = write_csv(tmp_path, [*_rows(1), _row(open_at_utc="2017-06-01T15:00:00+00:00")])

    result = _import(path, calendar)

    assert "outside the calendar coverage" in result.quarantined[0].reason


def test_should_sort_bars_and_count_out_of_order_rows_when_input_is_unordered(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    path = write_csv(tmp_path, list(reversed(_rows(3))))

    result = _import(path, calendar)

    assert [bar.open_at for bar in result.bars] == [_minute(0), _minute(1), _minute(2)]
    assert result.out_of_order_rows == 2
