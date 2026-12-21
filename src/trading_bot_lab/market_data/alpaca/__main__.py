"""CLI for Alpaca historical bars.

fetch   (network, credentials from the environment): exit 0 complete, 1 refused/incomplete.
convert (offline): exit 0 clean, 2 rows quarantined, 1 refused (same codes as the importer).
"""

import argparse
import os
import sys
import time
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from trading_bot_lab.domain.market_bar import Timeframe
from trading_bot_lab.market_data.alpaca.client import (
    AlpacaError,
    BarRequest,
    HttpTransport,
    UrllibTransport,
    credentials_from_env,
)
from trading_bot_lab.market_data.alpaca.convert import convert_download
from trading_bot_lab.market_data.alpaca.download import download_bars
from trading_bot_lab.market_data.csv_import import BarFileError

EXIT_OK = 0
EXIT_REFUSED = 1
EXIT_QUARANTINED = 2


def main(
    argv: list[str] | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    transport: HttpTransport | None = None,
) -> int:
    args = _parser().parse_args(argv)
    if args.command == "fetch":
        return _fetch(args, os.environ if environ is None else environ, transport)
    return _convert(args)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m trading_bot_lab.market_data.alpaca")
    commands = parser.add_subparsers(dest="command", required=True)

    fetch = commands.add_parser("fetch", help="download raw bar pages (network)")
    fetch.add_argument("--symbols", required=True, help="comma-separated, e.g. ABCD,WXYZ")
    fetch.add_argument("--timeframe", type=Timeframe, choices=list(Timeframe), required=True)
    fetch.add_argument("--start", required=True, help="RFC-3339 UTC, e.g. 2026-03-06T09:00:00Z")
    fetch.add_argument("--end", required=True, help="RFC-3339 UTC")
    fetch.add_argument("--out", type=Path, required=True, help="new raw directory")

    convert = commands.add_parser("convert", help="raw pages -> bar-csv/1 + report (offline)")
    convert.add_argument("--raw", type=Path, required=True, help="complete raw directory")
    convert.add_argument("--out", type=Path, required=True, help="new output directory")
    convert.add_argument("--availability-delay-seconds", type=Decimal, default=Decimal(0))
    return parser


def _fetch(
    args: argparse.Namespace, environ: Mapping[str, str], transport: HttpTransport | None
) -> int:
    try:
        credentials = credentials_from_env(environ)
        request = BarRequest(
            symbols=tuple(args.symbols.split(",")),
            timeframe=args.timeframe,
            start=_instant(args.start),
            end=_instant(args.end),
        )
        result = download_bars(
            request,
            credentials,
            transport if transport is not None else UrllibTransport(),
            args.out,
            sleep=time.sleep,
            now=lambda: datetime.now(UTC),
        )
    except (AlpacaError, FileExistsError, ValueError) as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return EXIT_REFUSED
    print(f"complete: {result.pages} page(s) -> {result.out_dir}")
    return EXIT_OK


def _convert(args: argparse.Namespace) -> int:
    delay_seconds: Decimal = args.availability_delay_seconds
    if not delay_seconds.is_finite() or delay_seconds < 0:
        print("REFUSED: --availability-delay-seconds must be >= 0", file=sys.stderr)
        return EXIT_REFUSED
    try:
        result = convert_download(
            args.raw,
            args.out,
            availability_delay=_seconds(delay_seconds),
        )
    except (AlpacaError, BarFileError, FileExistsError) as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return EXIT_REFUSED
    report = result.report
    print(
        f"{report.file_name}: {report.bars_imported} bars, {report.rows_quarantined} "
        f"quarantined, {len(report.days)} symbol-days -> {args.out}"
    )
    return EXIT_QUARANTINED if result.quarantined else EXIT_OK


def _instant(text: str) -> datetime:
    """Parse an RFC-3339 instant; zone-less values stay naive and the request refuses them."""
    return datetime.fromisoformat(text)


def _seconds(value: Decimal) -> timedelta:
    return timedelta(microseconds=int(value * 10**6))


if __name__ == "__main__":
    raise SystemExit(main())
