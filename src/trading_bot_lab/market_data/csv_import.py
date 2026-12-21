"""Importer for the lab's canonical bar CSV (bar-csv/1).

Every source (Alpaca first, see ADR-010) writes this format; this module reads only it.
A file that cannot be trusted as a whole raises BarFileError. A bad row is quarantined
with its reason and never repaired.
"""

import csv
import hashlib
import io
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from trading_bot_lab.domain.market_bar import InvalidBarError, MarketBar, Timeframe
from trading_bot_lab.market_data.calendar import CalendarError, MarketSession, UsEquityCalendar
from trading_bot_lab.market_data.coverage import ImportReport, build_day_coverage

CANONICAL_FORMAT = "bar-csv/1"
CANONICAL_HEADER = (
    "symbol",
    "timeframe",
    "open_at_utc",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "feed",
)


_PLAIN_DECIMAL = re.compile(r"[0-9]+(\.[0-9]+)?")


class BarFileError(ValueError):
    """The file as a whole cannot be trusted; nothing is imported."""


class _RowError(ValueError):
    """A single row cannot become a bar; it goes to quarantine with this reason."""


@dataclass(frozen=True, slots=True)
class QuarantinedRow:
    line: int
    reason: str
    raw: str


@dataclass(frozen=True, slots=True)
class ImportResult:
    bars: tuple[MarketBar, ...]
    quarantined: tuple[QuarantinedRow, ...]
    out_of_order_rows: int
    report: ImportReport


def import_bar_csv(
    path: Path,
    *,
    availability_delay: timedelta = timedelta(0),
    calendar: UsEquityCalendar | None = None,
) -> ImportResult:
    raw_bytes = path.read_bytes()
    rows = _read_rows(path.name, raw_bytes)
    timeframe = _single_timeframe(path.name, rows)
    session_calendar = calendar if calendar is not None else UsEquityCalendar()

    quarantined: list[QuarantinedRow] = []
    parsed: list[tuple[_CsvRow, MarketBar]] = []
    for row in rows:
        try:
            bar = _parse_row(row.fields, availability_delay)
            _require_trading_session(bar, session_calendar)
        except _RowError as error:
            quarantined.append(_quarantine(row, str(error)))
            continue
        parsed.append((row, bar))

    accepted = _drop_duplicates(parsed, quarantined)
    bars = tuple(sorted(accepted, key=_bar_key))
    out_of_order_rows = _count_out_of_order(accepted)
    report = ImportReport(
        file_name=path.name,
        sha256=hashlib.sha256(raw_bytes).hexdigest(),
        format=CANONICAL_FORMAT,
        timeframe=timeframe,
        availability_delay=availability_delay,
        rows_read=len(rows),
        bars_imported=len(bars),
        rows_quarantined=len(quarantined),
        out_of_order_rows=out_of_order_rows,
        feeds=tuple(sorted({bar.feed for bar in bars})),
        days=build_day_coverage(bars, session_calendar),
    )
    return ImportResult(
        bars=bars,
        quarantined=tuple(sorted(quarantined, key=lambda q: q.line)),
        out_of_order_rows=out_of_order_rows,
        report=report,
    )


def _quarantine(row: "_CsvRow", reason: str) -> QuarantinedRow:
    return QuarantinedRow(line=row.line, reason=reason, raw=row.raw)


def _bar_key(bar: MarketBar) -> tuple[str, datetime]:
    return (bar.symbol, bar.open_at)


def _require_trading_session(bar: MarketBar, calendar: UsEquityCalendar) -> None:
    try:
        session = calendar.session_at(bar.open_at)
    except CalendarError as error:
        raise _RowError(str(error)) from error
    if session is MarketSession.CLOSED:
        raise _RowError("outside trading session")


def _drop_duplicates(
    parsed: list[tuple["_CsvRow", MarketBar]], quarantined: list[QuarantinedRow]
) -> list[MarketBar]:
    """Exact duplicates keep the first row; conflicting duplicates are all quarantined."""
    groups: dict[tuple[str, Timeframe, datetime], list[tuple[_CsvRow, MarketBar]]] = {}
    for row, bar in parsed:
        groups.setdefault((bar.symbol, bar.timeframe, bar.open_at), []).append((row, bar))

    accepted: list[MarketBar] = []
    for group in groups.values():
        first_bar = group[0][1]
        if all(bar == first_bar for _row, bar in group):
            accepted.append(first_bar)
            quarantined.extend(_quarantine(row, "duplicate") for row, _bar in group[1:])
        else:
            quarantined.extend(_quarantine(row, "conflicting duplicate") for row, _bar in group)
    return accepted


def _count_out_of_order(bars_in_input_order: list[MarketBar]) -> int:
    latest_by_symbol: dict[str, datetime] = {}
    out_of_order = 0
    for bar in bars_in_input_order:
        latest = latest_by_symbol.get(bar.symbol)
        if latest is not None and bar.open_at < latest:
            out_of_order += 1
        else:
            latest_by_symbol[bar.symbol] = bar.open_at
    return out_of_order


@dataclass(frozen=True, slots=True)
class _CsvRow:
    line: int
    fields: list[str]
    raw: str


def _read_rows(file_name: str, raw_bytes: bytes) -> list[_CsvRow]:
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as error:
        raise BarFileError(f"{file_name}: file is not valid UTF-8 ({error.reason})") from error

    physical_lines = text.splitlines()
    reader = csv.reader(io.StringIO(text, newline=""))
    header = next(reader, [])
    if tuple(header) != CANONICAL_HEADER:
        raise BarFileError(
            f"{file_name}: header must be exactly {','.join(CANONICAL_HEADER)!r}, "
            f"got {','.join(header)!r}"
        )
    rows = [
        _CsvRow(line=reader.line_num, fields=fields, raw=physical_lines[reader.line_num - 1])
        for fields in reader
        if fields
    ]
    if not rows:
        raise BarFileError(f"{file_name}: no data rows")
    return rows


def _single_timeframe(file_name: str, rows: list[_CsvRow]) -> Timeframe:
    """The one timeframe of the file, from rows with the canonical column count."""
    values = {row.fields[1] for row in rows if len(row.fields) == len(CANONICAL_HEADER)}
    if len(values) > 1:
        raise BarFileError(f"{file_name}: rows mix timeframes {sorted(values)}")
    if not values:
        raise BarFileError(f"{file_name}: no row has {len(CANONICAL_HEADER)} columns")
    value = values.pop()
    try:
        return Timeframe(value)
    except ValueError as error:
        raise BarFileError(f"{file_name}: unsupported timeframe {value!r}") from error


def _parse_row(fields: list[str], availability_delay: timedelta) -> MarketBar:
    if len(fields) != len(CANONICAL_HEADER):
        raise _RowError(f"expected {len(CANONICAL_HEADER)} columns, got {len(fields)}")
    symbol, timeframe_text, open_at_text, open_, high, low, close, volume, feed = fields
    try:
        timeframe = Timeframe(timeframe_text)
    except ValueError as error:
        raise _RowError(f"timeframe: unsupported value {timeframe_text!r}") from error
    open_at = _parse_utc("open_at_utc", open_at_text)
    close_at = open_at + timeframe.duration
    try:
        return MarketBar(
            symbol=symbol,
            timeframe=timeframe,
            open_at=open_at,
            close_at=close_at,
            available_at=close_at + availability_delay,
            open=_parse_decimal("open", open_),
            high=_parse_decimal("high", high),
            low=_parse_decimal("low", low),
            close=_parse_decimal("close", close),
            volume=_parse_volume(volume),
            feed=feed,
        )
    except InvalidBarError as error:
        raise _RowError(str(error)) from error


def _parse_utc(column: str, text: str) -> datetime:
    try:
        value = datetime.fromisoformat(text)
    except ValueError as error:
        raise _RowError(f"{column}: not an ISO 8601 timestamp: {text!r}") from error
    if value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise _RowError(f"{column}: must carry an explicit UTC designator, got {text!r}")
    return value.astimezone(UTC)


def _parse_decimal(column: str, text: str) -> Decimal:
    """Plain decimal only: no sign, exponent, separators or whitespace that Decimal() accepts."""
    if _PLAIN_DECIMAL.fullmatch(text) is None:
        raise _RowError(f"{column}: not a plain decimal number: {text!r}")
    return Decimal(text)


def _parse_volume(text: str) -> int:
    if not (text.isascii() and text.isdigit()):
        raise _RowError(f"volume: must be a non-negative integer, got {text!r}")
    return int(text)
