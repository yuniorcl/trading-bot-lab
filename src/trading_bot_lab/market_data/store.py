"""Partitioned, immutable Parquet store of validated bars, read through DuckDB.

Layout: <store>/bars/feed=<FEED>/timeframe=<TF>/symbol=<SYM>/date=<NY day>/
        {bars.parquet, manifest.json}

Ingest is all or nothing: every partition is built in a staging directory first; any
unrepresentable value or conflicting existing partition aborts before the store changes.
Identical data is a no-op. Loading verifies each Parquet hash against its manifest.
"""

import hashlib
import json
import os
import re
import shutil
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

import duckdb

from trading_bot_lab.domain.market_bar import SYMBOL_PATTERN, MarketBar, Timeframe
from trading_bot_lab.market_data.calendar import NEW_YORK, UsEquityCalendar
from trading_bot_lab.market_data.coverage import DayCoverage
from trading_bot_lab.market_data.csv_import import CANONICAL_FORMAT, import_bar_csv

STORE_FORMAT = "bar-store/1"
PARQUET_FILE = "bars.parquet"
MANIFEST_FILE = "manifest.json"
PRICE_SCALE = 8
_PRICE_QUANTUM = Decimal(1).scaleb(-PRICE_SCALE)
_PRICE_LIMIT = Decimal(10) ** (20 - PRICE_SCALE)  # DECIMAL(20,8): 12 integer digits
_FEED_PATTERN = re.compile(r"[A-Z0-9][A-Z0-9_\-]*")
_COLUMNS = (
    "symbol VARCHAR, timeframe VARCHAR, open_at TIMESTAMPTZ, close_at TIMESTAMPTZ, "
    "available_at TIMESTAMPTZ, open DECIMAL(20,8), high DECIMAL(20,8), low DECIMAL(20,8), "
    "close DECIMAL(20,8), volume BIGINT, feed VARCHAR"
)


class StoreError(ValueError):
    """The store refused the operation; nothing was changed."""


@dataclass(frozen=True, slots=True, order=True)
class PartitionKey:
    feed: str
    timeframe: Timeframe
    symbol: str
    trading_day: date

    def __post_init__(self) -> None:
        # Feed and symbol become directory names: refuse anything that could leave the store.
        if not _FEED_PATTERN.fullmatch(self.feed):
            raise StoreError(f"feed {self.feed!r} is not a safe partition name (A-Z, 0-9, _ or -)")
        if not SYMBOL_PATTERN.fullmatch(self.symbol):
            raise StoreError(f"symbol {self.symbol!r} is not a valid partition name")

    @property
    def relative_path(self) -> Path:
        return Path(
            "bars",
            f"feed={self.feed}",
            f"timeframe={self.timeframe.value}",
            f"symbol={self.symbol}",
            f"date={self.trading_day.isoformat()}",
        )


@dataclass(frozen=True, slots=True)
class IngestResult:
    new: tuple[PartitionKey, ...]
    unchanged: tuple[PartitionKey, ...]
    bars_stored: int
    rows_quarantined: int


@dataclass(frozen=True, slots=True)
class LoadedBars:
    bars: tuple[MarketBar, ...]
    partitions: tuple[PartitionKey, ...]
    missing_days: tuple[date, ...]
    fingerprint: str


# --- Ingest -------------------------------------------------------------------------------


def ingest_csv(
    csv_path: Path,
    store_root: Path,
    *,
    availability_delay: timedelta = timedelta(0),
    calendar: UsEquityCalendar | None = None,
) -> IngestResult:
    result = import_bar_csv(csv_path, availability_delay=availability_delay, calendar=calendar)
    for bar in result.bars:
        _require_representable(bar)

    groups: dict[PartitionKey, list[MarketBar]] = {}  # keys validate feed/symbol before IO
    for bar in result.bars:
        groups.setdefault(_key(bar), []).append(bar)
    coverage = {(day.symbol, day.trading_day): day for day in result.report.days}
    source_sha256 = result.report.sha256

    store_root.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".staging-", dir=store_root))
    try:
        new: list[PartitionKey] = []
        unchanged: list[PartitionKey] = []
        conflicts: list[str] = []
        for key in sorted(groups):
            staged = staging / key.relative_path
            staged.mkdir(parents=True)
            _write_parquet(staged / PARQUET_FILE, groups[key])
            manifest = _manifest(
                key,
                staged / PARQUET_FILE,
                len(groups[key]),
                source_file=csv_path.name,
                source_sha256=source_sha256,
                availability_delay=availability_delay,
                coverage=coverage[(key.symbol, key.trading_day)],
                rows_quarantined=len(result.quarantined),
            )
            (staged / MANIFEST_FILE).write_text(manifest, encoding="utf-8")

            existing = store_root / key.relative_path
            if not existing.exists():
                new.append(key)
            elif _same_bytes(existing / PARQUET_FILE, staged / PARQUET_FILE):
                unchanged.append(key)
            else:
                conflicts.append(key.relative_path.as_posix())
        if conflicts:
            raise StoreError(
                "existing partition(s) hold different data, nothing was written: "
                + ", ".join(conflicts)
            )
        for key in new:
            target = store_root / key.relative_path
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(staging / key.relative_path, target)
    finally:
        shutil.rmtree(staging, ignore_errors=True)

    return IngestResult(
        new=tuple(new),
        unchanged=tuple(unchanged),
        bars_stored=len(result.bars),
        rows_quarantined=len(result.quarantined),
    )


def _key(bar: MarketBar) -> PartitionKey:
    return PartitionKey(
        feed=bar.feed,
        timeframe=bar.timeframe,
        symbol=bar.symbol,
        trading_day=bar.open_at.astimezone(NEW_YORK).date(),
    )


def _require_representable(bar: MarketBar) -> None:
    """DuckDB rounds silently on insert, so the scale is checked here, before writing."""
    for name, value in (
        ("open", bar.open),
        ("high", bar.high),
        ("low", bar.low),
        ("close", bar.close),
    ):
        try:
            fits = value.quantize(_PRICE_QUANTUM) == value and abs(value) < _PRICE_LIMIT
        except InvalidOperation:
            fits = False
        if not fits:
            raise StoreError(
                f"{bar.symbol} {bar.open_at.isoformat()} {name}={value} does not fit "
                f"DECIMAL(20,{PRICE_SCALE}); refusing instead of rounding"
            )


def _write_parquet(path: Path, bars: Sequence[MarketBar]) -> None:
    connection = _connection()
    try:
        connection.execute(f"CREATE TABLE bars ({_COLUMNS})")
        connection.executemany(
            "INSERT INTO bars VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    bar.symbol,
                    bar.timeframe.value,
                    bar.open_at,
                    bar.close_at,
                    bar.available_at,
                    bar.open,
                    bar.high,
                    bar.low,
                    bar.close,
                    bar.volume,
                    bar.feed,
                )
                for bar in bars
            ],
        )
        connection.table("bars").order("open_at").write_parquet(str(path))
    finally:
        connection.close()


def _manifest(
    key: PartitionKey,
    parquet: Path,
    row_count: int,
    *,
    source_file: str,
    source_sha256: str,
    availability_delay: timedelta,
    coverage: DayCoverage,
    rows_quarantined: int,
) -> str:
    data = {
        "store_format": STORE_FORMAT,
        "source_file": source_file,
        "source_sha256": source_sha256,
        "source_format": CANONICAL_FORMAT,
        "parquet_sha256": _sha256(parquet),
        "row_count": row_count,
        "feed": key.feed,
        "timeframe": key.timeframe.value,
        "symbol": key.symbol,
        "trading_day": key.trading_day.isoformat(),
        "availability_delay_seconds": _seconds(availability_delay),
        "coverage": {
            "premarket_bars": coverage.premarket_bars,
            "regular_bars": coverage.regular_bars,
            "after_hours_bars": coverage.after_hours_bars,
            "expected_regular_bars": coverage.expected_regular_bars,
            "gap_count": len(coverage.gaps),
        },
        "import_rows_quarantined": rows_quarantined,
    }
    return json.dumps(data, sort_keys=True, indent=2) + "\n"


# --- Load ---------------------------------------------------------------------------------


def load_bars(
    store_root: Path,
    *,
    symbol: str,
    timeframe: Timeframe,
    feed: str,
    first_day: date,
    last_day: date,
    calendar: UsEquityCalendar | None = None,
) -> LoadedBars:
    if first_day > last_day:
        raise StoreError("first_day must not be after last_day")
    session_calendar = calendar if calendar is not None else UsEquityCalendar()

    partitions: list[PartitionKey] = []
    missing: list[date] = []
    lines: list[str] = []
    day = first_day
    while day <= last_day:
        if session_calendar.regular_hours(day) is not None:
            key = PartitionKey(feed=feed, timeframe=timeframe, symbol=symbol, trading_day=day)
            directory = store_root / key.relative_path
            if directory.is_dir():
                lines.append(f"{key.relative_path.as_posix()} {_verified_sha256(directory)}")
                partitions.append(key)
            else:
                missing.append(day)
        day += timedelta(days=1)

    bars = _read_bars([store_root / key.relative_path / PARQUET_FILE for key in partitions])
    return LoadedBars(
        bars=bars,
        partitions=tuple(partitions),
        missing_days=tuple(missing),
        fingerprint=hashlib.sha256("\n".join(sorted(lines)).encode()).hexdigest(),
    )


def _verified_sha256(directory: Path) -> str:
    try:
        manifest = json.loads((directory / MANIFEST_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise StoreError(f"{directory}: unreadable manifest ({error})") from error
    actual = _sha256(directory / PARQUET_FILE)
    if not isinstance(manifest, dict) or manifest.get("parquet_sha256") != actual:
        raise StoreError(f"{directory}: {PARQUET_FILE} does not match its manifest hash")
    return actual


def _read_bars(paths: list[Path]) -> tuple[MarketBar, ...]:
    if not paths:
        return ()
    connection = _connection()
    try:
        rows = (
            connection.read_parquet([str(path) for path in paths])
            .select(
                "symbol, timeframe, open_at, close_at, available_at, "
                "open, high, low, close, volume, feed"
            )
            .order("open_at")
            .fetchall()
        )
    finally:
        connection.close()
    return tuple(
        MarketBar(
            symbol=symbol,
            timeframe=Timeframe(timeframe),
            open_at=_utc(open_at),
            close_at=_utc(close_at),
            available_at=_utc(available_at),
            open=_trim(open_),
            high=_trim(high),
            low=_trim(low),
            close=_trim(close),
            volume=volume,
            feed=feed,
        )
        for (
            symbol,
            timeframe,
            open_at,
            close_at,
            available_at,
            open_,
            high,
            low,
            close,
            volume,
            feed,
        ) in rows
    )


# --- Helpers ------------------------------------------------------------------------------


def _connection() -> duckdb.DuckDBPyConnection:
    """In-memory DuckDB, one thread (deterministic Parquet bytes), UTC instants."""
    connection = duckdb.connect(":memory:")
    connection.execute("SET threads = 1")
    connection.execute("SET TimeZone = 'UTC'")
    return connection


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _same_bytes(left: Path, right: Path) -> bool:
    return left.is_file() and left.read_bytes() == right.read_bytes()


def _utc(value: datetime) -> datetime:
    """DuckDB returns its own UTC tzinfo object; the domain requires `datetime.UTC`."""
    return value.astimezone(UTC)


def _trim(value: Decimal) -> Decimal:
    """Drop the scale-8 padding (5.65270000 -> 5.6527) without exponent notation."""
    normalized = value.normalize()
    exponent = normalized.as_tuple().exponent
    if isinstance(exponent, int) and exponent > 0:
        return normalized.quantize(Decimal(1))
    return normalized


def _seconds(value: timedelta) -> str:
    seconds = Decimal(value.days * 86_400 + value.seconds) + Decimal(value.microseconds) / 10**6
    return str(_trim(seconds)) if seconds else "0"
