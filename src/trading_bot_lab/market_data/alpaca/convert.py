"""Convert a complete raw Alpaca download into canonical `bar-csv/1`, then validate it.

Offline and deterministic. JSON numbers are parsed as Decimal from their text, never as
float. A bar that cannot be represented stops the conversion; a representable bar that
breaks a market rule is written unchanged so the importer quarantines it with a reason.
"""

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from trading_bot_lab.domain.market_bar import Timeframe
from trading_bot_lab.market_data.alpaca.client import ALPACA_TIMEFRAMES, AlpacaError
from trading_bot_lab.market_data.alpaca.download import MANIFEST_FILE, STATUS_COMPLETE
from trading_bot_lab.market_data.calendar import UsEquityCalendar
from trading_bot_lab.market_data.csv_import import (
    CANONICAL_HEADER,
    ImportResult,
    import_bar_csv,
)
from trading_bot_lab.market_data.report_io import write_import_report

FEED_LABEL = "SIP"
_PRICE_FIELDS = ("o", "h", "l", "c")
_TIMESTAMP = re.compile(
    r"(?P<base>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(?P<fraction>\d+))?"
    r"(?P<zone>Z|[+-]\d{2}:\d{2})"
)
_FROM_ALPACA_TIMEFRAME = {alpaca: lab for lab, alpaca in ALPACA_TIMEFRAMES.items()}


class ConversionError(AlpacaError):
    """The raw download cannot be converted; nothing is written."""


@dataclass(frozen=True, slots=True)
class _Row:
    symbol: str
    open_at: datetime
    fields: tuple[str, ...]


def convert_download(
    raw_dir: Path,
    out_dir: Path,
    *,
    availability_delay: timedelta = timedelta(0),
    calendar: UsEquityCalendar | None = None,
) -> ImportResult:
    manifest = _read_manifest(raw_dir)
    timeframe = _timeframe(manifest)
    rows: list[_Row] = []
    for page_file in _verified_pages(raw_dir, manifest):
        rows.extend(_page_rows(page_file, timeframe))
    rows.sort(key=lambda row: (row.symbol, row.open_at))

    out_dir.mkdir(parents=True, exist_ok=False)
    csv_path = out_dir / f"{raw_dir.name}.csv"
    lines = [",".join(CANONICAL_HEADER), *(",".join(row.fields) for row in rows)]
    with csv_path.open("x", encoding="utf-8", newline="") as handle:
        handle.write("\n".join(lines) + "\n")

    result = import_bar_csv(csv_path, availability_delay=availability_delay, calendar=calendar)
    write_import_report(result, out_dir)
    return result


def _read_manifest(raw_dir: Path) -> dict[str, object]:
    path = raw_dir / MANIFEST_FILE
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ConversionError(f"{path}: cannot read manifest ({error})") from error
    if not isinstance(manifest, dict):
        raise ConversionError(f"{path}: manifest must be an object")
    if manifest.get("status") != STATUS_COMPLETE:
        raise ConversionError(
            f"{path}: download is {manifest.get('status')!r}, not {STATUS_COMPLETE!r} "
            f"({manifest.get('error')})"
        )
    return manifest


def _timeframe(manifest: dict[str, object]) -> Timeframe:
    params = manifest.get("params")
    value = params.get("timeframe") if isinstance(params, dict) else None
    if not isinstance(value, str) or value not in _FROM_ALPACA_TIMEFRAME:
        raise ConversionError(f"manifest: unsupported timeframe {value!r}")
    return _FROM_ALPACA_TIMEFRAME[value]


def _verified_pages(raw_dir: Path, manifest: dict[str, object]) -> list[Path]:
    pages = manifest.get("pages")
    if not isinstance(pages, list) or not pages:
        raise ConversionError("manifest: no pages listed")
    verified: list[Path] = []
    for page in pages:
        if not isinstance(page, dict):
            raise ConversionError("manifest: malformed page entry")
        path = raw_dir / str(page.get("file"))
        if not path.is_file():
            raise ConversionError(f"{path.name}: listed in manifest but missing")
        if hashlib.sha256(path.read_bytes()).hexdigest() != page.get("sha256"):
            raise ConversionError(f"{path.name}: SHA-256 differs from the manifest")
        verified.append(path)
    return verified


def _page_rows(page_file: Path, timeframe: Timeframe) -> list[_Row]:
    data = json.loads(page_file.read_bytes(), parse_float=Decimal, parse_int=Decimal)
    bars_by_symbol = data["bars"]
    rows: list[_Row] = []
    for symbol in sorted(bars_by_symbol):
        for index, bar in enumerate(bars_by_symbol[symbol]):
            where = f"{page_file.name}: {symbol}[{index}]"
            if not isinstance(bar, dict):
                raise ConversionError(f"{where}: bar must be an object")
            open_at = _timestamp(where, bar.get("t"))
            prices = [_price(where, name, bar.get(name)) for name in _PRICE_FIELDS]
            rows.append(
                _Row(
                    symbol=symbol,
                    open_at=open_at,
                    fields=(
                        symbol,
                        timeframe.value,
                        open_at.isoformat(),
                        *prices,
                        _volume(where, bar.get("v")),
                        FEED_LABEL,
                    ),
                )
            )
    return rows


def _timestamp(where: str, value: object) -> datetime:
    match = _TIMESTAMP.fullmatch(value) if isinstance(value, str) else None
    if match is None:
        raise ConversionError(f"{where}: field `t` is not an RFC-3339 timestamp: {value!r}")
    fraction = match.group("fraction")
    if fraction is not None and fraction.strip("0"):
        raise ConversionError(f"{where}: field `t` has a non-zero sub-second part: {value!r}")
    zone = "+00:00" if match.group("zone") == "Z" else match.group("zone")
    return datetime.fromisoformat(match.group("base") + zone).astimezone(UTC)


def _price(where: str, name: str, value: object) -> str:
    if not isinstance(value, Decimal) or not value.is_finite():
        raise ConversionError(f"{where}: field `{name}` must be a JSON number, got {value!r}")
    return format(value, "f")


def _volume(where: str, value: object) -> str:
    if (
        not isinstance(value, Decimal)
        or not value.is_finite()
        or value != value.to_integral_value()
    ):
        raise ConversionError(f"{where}: field `v` must be an integer, got {value!r}")
    return str(int(value))
