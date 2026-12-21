"""Point-in-time watchlist (`watchlist/1`): which symbol-days were selected, when and why.

Guards the two classic universe leaks: hindsight selection (choosing after the day ended)
and lookahead attributes (a float published after the trading day). A watchlist is small
and hand-made, so any problem rejects the whole file, listing every problem with its line.
Unknown float stays unknown: nothing is estimated.
"""

import csv
import hashlib
import io
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from trading_bot_lab.domain.market_bar import SYMBOL_PATTERN
from trading_bot_lab.market_data.calendar import (
    AFTER_HOURS_END_ET,
    NEW_YORK,
    CalendarError,
    UsEquityCalendar,
)

WATCHLIST_FORMAT = "watchlist/1"
WATCHLIST_HEADER = (
    "trading_day",
    "symbol",
    "selected_at_utc",
    "source",
    "float_shares",
    "float_as_of",
    "float_source",
    "note",
)


@dataclass(frozen=True, slots=True)
class WatchlistProblem:
    line: int
    reason: str


class WatchlistError(ValueError):
    """The watchlist cannot be trusted as a universe definition; no entry is returned."""

    def __init__(self, file_name: str, problems: list[WatchlistProblem]) -> None:
        self.file_name = file_name
        self.problems = tuple(problems)
        details = "; ".join(
            f"line {problem.line}: {problem.reason}" if problem.line else problem.reason
            for problem in problems
        )
        super().__init__(f"{file_name}: {details}")


class _RowError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class FloatInfo:
    shares: int
    as_of: date
    source: str


@dataclass(frozen=True, slots=True)
class WatchlistEntry:
    trading_day: date
    symbol: str
    selected_at: datetime
    source: str
    float_info: FloatInfo | None
    note: str


@dataclass(frozen=True, slots=True)
class Watchlist:
    entries: tuple[WatchlistEntry, ...]
    file_name: str
    sha256: str

    def symbols_for(self, day: date) -> tuple[str, ...]:
        return tuple(sorted(entry.symbol for entry in self.entries if entry.trading_day == day))

    def is_eligible(self, symbol: str, instant: datetime) -> bool:
        """True only on the entry's New York trading day and from its `selected_at` onward:
        the universe cannot be used before it existed."""
        if instant.tzinfo is None or instant.utcoffset() != timedelta(0):
            raise ValueError("instant must be a UTC datetime")
        day = instant.astimezone(NEW_YORK).date()
        return any(
            entry.symbol == symbol and entry.trading_day == day and instant >= entry.selected_at
            for entry in self.entries
        )


def load_watchlist(path: Path, *, calendar: UsEquityCalendar | None = None) -> Watchlist:
    raw_bytes = path.read_bytes()
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as error:
        raise WatchlistError(
            path.name, [WatchlistProblem(0, f"file is not valid UTF-8 ({error.reason})")]
        ) from error

    reader = csv.reader(io.StringIO(text, newline=""))
    header = next(reader, [])
    if tuple(header) != WATCHLIST_HEADER:
        raise WatchlistError(
            path.name,
            [WatchlistProblem(0, f"header must be exactly {','.join(WATCHLIST_HEADER)!r}")],
        )

    session_calendar = calendar if calendar is not None else UsEquityCalendar()
    entries: list[WatchlistEntry] = []
    problems: list[WatchlistProblem] = []
    seen: set[tuple[date, str]] = set()
    for fields in reader:
        if not fields:
            continue
        line = reader.line_num
        try:
            entry = _parse_row(fields, session_calendar)
        except _RowError as error:
            problems.append(WatchlistProblem(line, str(error)))
            continue
        key = (entry.trading_day, entry.symbol)
        if key in seen:
            problems.append(
                WatchlistProblem(line, f"duplicate {entry.symbol} on {entry.trading_day}")
            )
            continue
        seen.add(key)
        entries.append(entry)

    if problems:
        raise WatchlistError(path.name, problems)
    if not entries:
        raise WatchlistError(path.name, [WatchlistProblem(0, "no entries")])
    return Watchlist(
        entries=tuple(entries),
        file_name=path.name,
        sha256=hashlib.sha256(raw_bytes).hexdigest(),
    )


def _parse_row(fields: list[str], calendar: UsEquityCalendar) -> WatchlistEntry:
    if len(fields) != len(WATCHLIST_HEADER):
        raise _RowError(f"expected {len(WATCHLIST_HEADER)} columns, got {len(fields)}")
    day_text, symbol, selected_text, source, shares_text, as_of_text, float_source, note = fields

    trading_day = _parse_date("trading_day", day_text)
    if not SYMBOL_PATTERN.fullmatch(symbol):
        raise _RowError(f"symbol: invalid value {symbol!r}")
    selected_at = _parse_utc(selected_text)
    if not source.strip():
        raise _RowError("source must not be empty")
    _require_trading_day(trading_day, calendar)

    day_end = datetime.combine(trading_day, AFTER_HOURS_END_ET, NEW_YORK).astimezone(UTC)
    if selected_at >= day_end:
        raise _RowError(
            f"hindsight: selected at {selected_at.isoformat()}, after the {trading_day} "
            f"session ended ({day_end.isoformat()})"
        )
    return WatchlistEntry(
        trading_day=trading_day,
        symbol=symbol,
        selected_at=selected_at,
        source=source,
        float_info=_parse_float(trading_day, shares_text, as_of_text, float_source),
        note=note,
    )


def _require_trading_day(day: date, calendar: UsEquityCalendar) -> None:
    try:
        hours = calendar.regular_hours(day)
    except CalendarError as error:
        raise _RowError(str(error)) from error
    if hours is None:
        raise _RowError(f"{day} is not a trading day")


def _parse_float(
    trading_day: date, shares_text: str, as_of_text: str, source: str
) -> FloatInfo | None:
    present = [bool(value.strip()) for value in (shares_text, as_of_text, source)]
    if not any(present):
        return None
    if not all(present):
        raise _RowError("float_shares, float_as_of and float_source go together: all or none")
    if not (shares_text.isascii() and shares_text.isdigit()) or int(shares_text) <= 0:
        raise _RowError(f"float_shares must be a positive integer, got {shares_text!r}")
    as_of = _parse_date("float_as_of", as_of_text)
    if as_of > trading_day:
        raise _RowError(
            f"float_as_of {as_of} is in the future for trading day {trading_day} (lookahead)"
        )
    return FloatInfo(shares=int(shares_text), as_of=as_of, source=source)


def _parse_date(column: str, text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError as error:
        raise _RowError(f"{column}: not a YYYY-MM-DD date: {text!r}") from error


def _parse_utc(text: str) -> datetime:
    try:
        value = datetime.fromisoformat(text)
    except ValueError as error:
        raise _RowError(f"selected_at_utc: not an ISO 8601 timestamp: {text!r}") from error
    if value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise _RowError(f"selected_at_utc: must carry an explicit UTC designator, got {text!r}")
    return value.astimezone(UTC)
