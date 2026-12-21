import hashlib
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from trading_bot_lab.market_data.calendar import UsEquityCalendar
from trading_bot_lab.market_data.watchlist import (
    FloatInfo,
    Watchlist,
    WatchlistError,
    load_watchlist,
)

HEADER = "trading_day,symbol,selected_at_utc,source,float_shares,float_as_of,float_source,note"
ROW_CSBR = (
    "2026-12-18,CSBR,2026-12-18T14:45:00Z,manual-scanner,"
    "4200000,2026-12-17,broker-profile,gap up on news"
)
ROW_ABCD = "2026-12-18,ABCD,2026-12-18T12:10:00+00:00,manual-scanner,,,,"


def _write(tmp_path: Path, *rows: str, header: str = HEADER) -> Path:
    path = tmp_path / "watchlist.csv"
    path.write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")
    return path


def _load(path: Path, calendar: UsEquityCalendar) -> Watchlist:
    return load_watchlist(path, calendar=calendar)


# --- Loading --------------------------------------------------------------------------------


def test_should_parse_entries_when_file_is_valid(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    watchlist = _load(_write(tmp_path, ROW_CSBR, ROW_ABCD), calendar)

    csbr = watchlist.entries[0]
    assert (csbr.trading_day, csbr.symbol, csbr.source) == (
        date(2026, 12, 18),
        "CSBR",
        "manual-scanner",
    )
    assert csbr.selected_at == datetime(2026, 12, 18, 14, 45, tzinfo=UTC)
    assert csbr.selected_at.tzinfo is UTC
    assert csbr.float_info == FloatInfo(
        shares=4_200_000, as_of=date(2026, 12, 17), source="broker-profile"
    )
    assert csbr.note == "gap up on news"
    assert len(watchlist.entries) == 2


def test_should_keep_float_unknown_when_float_fields_are_empty(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    watchlist = _load(_write(tmp_path, ROW_ABCD), calendar)

    assert watchlist.entries[0].float_info is None


def test_should_expose_file_hash_when_loaded(tmp_path: Path, calendar: UsEquityCalendar) -> None:
    path = _write(tmp_path, ROW_CSBR)

    watchlist = _load(path, calendar)

    assert watchlist.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    assert watchlist.file_name == "watchlist.csv"


@pytest.mark.parametrize(
    ("header", "rows", "fragment"),
    [
        ("trading_day,symbol,selected_at_utc,source", [ROW_CSBR], "header"),
        (HEADER, [], "no entries"),
    ],
    ids=["wrong-header", "empty"],
)
def test_should_reject_file_when_structure_is_wrong(
    tmp_path: Path,
    calendar: UsEquityCalendar,
    header: str,
    rows: list[str],
    fragment: str,
) -> None:
    with pytest.raises(WatchlistError, match=fragment):
        _load(_write(tmp_path, *rows, header=header), calendar)


def test_should_reject_file_when_not_utf8(tmp_path: Path, calendar: UsEquityCalendar) -> None:
    path = tmp_path / "watchlist.csv"
    path.write_bytes((HEADER + "\n2026-12-18,CAFÉ\n").encode("latin-1"))

    with pytest.raises(WatchlistError, match="UTF-8"):
        _load(path, calendar)


@pytest.mark.parametrize(
    ("row", "fragment"),
    [
        ("2026-12-18,CSBR,2026-12-18T14:45:00Z", "8 columns"),
        ("2026-12-18,csbr,2026-12-18T14:45:00Z,manual-scanner,,,,", "symbol"),
        ("18/12/2026,CSBR,2026-12-18T14:45:00Z,manual-scanner,,,,", "trading_day"),
        ("2026-12-18,CSBR,2026-12-18T14:45:00,manual-scanner,,,,", "selected_at_utc"),
        ("2026-12-18,CSBR,2026-12-18T09:45:00-05:00,manual-scanner,,,,", "selected_at_utc"),
        ("2026-12-18,CSBR,2026-12-18T14:45:00Z,,,,,", "source"),
        ("2026-12-19,CSBR,2026-12-19T14:45:00Z,manual-scanner,,,,", "not a trading day"),
        ("2026-12-25,CSBR,2026-12-25T14:45:00Z,manual-scanner,,,,", "not a trading day"),
        ("2026-12-18,CSBR,2026-12-19T01:00:00Z,manual-scanner,,,,", "hindsight"),
        ("2026-12-18,CSBR,2026-12-21T15:00:00Z,manual-scanner,,,,", "hindsight"),
        ("2026-12-18,CSBR,2026-12-18T14:45:00Z,manual-scanner,4200000,2026-12-20,x,", "future"),
        ("2026-12-18,CSBR,2026-12-18T14:45:00Z,manual-scanner,4200000,,,", "float"),
        ("2026-12-18,CSBR,2026-12-18T14:45:00Z,manual-scanner,0,2026-12-17,x,", "float_shares"),
        ("2026-12-18,CSBR,2026-12-18T14:45:00Z,manual-scanner,4.2M,2026-12-17,x,", "float_shares"),
    ],
)
def test_should_reject_file_naming_line_when_row_is_invalid(
    tmp_path: Path, calendar: UsEquityCalendar, row: str, fragment: str
) -> None:
    with pytest.raises(WatchlistError, match=rf"line 3: .*{fragment}"):
        _load(_write(tmp_path, ROW_ABCD, row), calendar)


def test_should_accept_selection_made_before_trading_day(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    row = "2026-12-18,CSBR,2026-12-15T23:00:00Z,weekly-list,,,,"

    assert len(_load(_write(tmp_path, row), calendar).entries) == 1


def test_should_reject_duplicate_day_and_symbol(tmp_path: Path, calendar: UsEquityCalendar) -> None:
    with pytest.raises(WatchlistError, match=r"line 3: .*duplicate"):
        _load(_write(tmp_path, ROW_CSBR, ROW_CSBR), calendar)


def test_should_list_every_problem_when_several_rows_are_invalid(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    bad_symbol = "2026-12-18,csbr,2026-12-18T14:45:00Z,manual-scanner,,,,"
    weekend = "2026-12-19,ABCD,2026-12-19T14:45:00Z,manual-scanner,,,,"

    with pytest.raises(WatchlistError) as raised:
        _load(_write(tmp_path, bad_symbol, ROW_CSBR, weekend), calendar)

    assert [problem.line for problem in raised.value.problems] == [2, 4]
    assert "line 2" in str(raised.value)
    assert "line 4" in str(raised.value)


# --- Eligibility ------------------------------------------------------------------------------

SELECTED_1445 = datetime(2026, 12, 18, 14, 45, tzinfo=UTC)


def test_should_list_sorted_symbols_when_asking_for_a_day(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    watchlist = _load(_write(tmp_path, ROW_CSBR, ROW_ABCD), calendar)

    assert watchlist.symbols_for(date(2026, 12, 18)) == ("ABCD", "CSBR")
    assert watchlist.symbols_for(date(2026, 12, 17)) == ()


@pytest.mark.parametrize(
    ("instant", "eligible"),
    [
        (SELECTED_1445 - timedelta(minutes=15), False),
        (SELECTED_1445, True),
        (SELECTED_1445 + timedelta(minutes=15), True),
        (datetime(2026, 12, 19, 0, 59, tzinfo=UTC), True),  # 19:59 ET, same NY day
        (datetime(2026, 12, 21, 15, 0, tzinfo=UTC), False),  # next trading day
    ],
    ids=["before-selection", "at-selection", "after-selection", "same-ny-evening", "next-day"],
)
def test_should_be_eligible_only_from_selection_within_its_day(
    tmp_path: Path, calendar: UsEquityCalendar, instant: datetime, eligible: bool
) -> None:
    watchlist = _load(_write(tmp_path, ROW_CSBR), calendar)

    assert watchlist.is_eligible("CSBR", instant) is eligible


def test_should_not_be_eligible_when_symbol_is_not_listed(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    watchlist = _load(_write(tmp_path, ROW_CSBR), calendar)

    assert watchlist.is_eligible("WXYZ", SELECTED_1445) is False


@pytest.mark.parametrize(
    "instant",
    [
        datetime(2026, 12, 18, 15, 0),
        datetime(2026, 12, 18, 10, 0, tzinfo=timezone(timedelta(hours=-5))),
    ],
    ids=["naive", "new-york-offset"],
)
def test_should_reject_instant_when_not_utc(
    tmp_path: Path, calendar: UsEquityCalendar, instant: datetime
) -> None:
    watchlist = _load(_write(tmp_path, ROW_CSBR), calendar)

    with pytest.raises(ValueError, match="UTC"):
        watchlist.is_eligible("CSBR", instant)
