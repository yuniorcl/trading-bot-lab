"""CLI: ingest a canonical bar CSV into the Parquet store (offline).

Exit status: 0 stored (new or unchanged partitions), 1 refused (nothing changed).
"""

import argparse
import sys
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from trading_bot_lab.market_data.csv_import import BarFileError
from trading_bot_lab.market_data.store import StoreError, ingest_csv

EXIT_OK = 0
EXIT_REFUSED = 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m trading_bot_lab.market_data.store_cli")
    commands = parser.add_subparsers(dest="command", required=True)
    ingest = commands.add_parser("ingest", help="validate a canonical CSV and store it")
    ingest.add_argument("csv", type=Path)
    ingest.add_argument("--store", type=Path, default=Path("data/store"))
    ingest.add_argument("--availability-delay-seconds", type=Decimal, default=Decimal(0))
    args = parser.parse_args(argv)

    delay_seconds: Decimal = args.availability_delay_seconds
    if not delay_seconds.is_finite() or delay_seconds < 0:
        print("REFUSED: --availability-delay-seconds must be >= 0", file=sys.stderr)
        return EXIT_REFUSED
    try:
        result = ingest_csv(
            args.csv,
            args.store,
            availability_delay=timedelta(microseconds=int(delay_seconds * 10**6)),
        )
    except (BarFileError, StoreError, FileNotFoundError) as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return EXIT_REFUSED

    print(
        f"{args.csv.name}: {result.bars_stored} bars, {result.rows_quarantined} quarantined; "
        f"{len(result.new)} new, {len(result.unchanged)} unchanged partition(s) -> {args.store}"
    )
    for key in result.new:
        print(f"  new       {key.relative_path.as_posix()}")
    for key in result.unchanged:
        print(f"  unchanged {key.relative_path.as_posix()}")
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
