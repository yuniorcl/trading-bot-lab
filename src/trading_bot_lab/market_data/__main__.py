"""CLI: import a canonical bar CSV and write report.json + quarantine.csv.

Exit status: 0 all rows imported, 2 some rows quarantined, 1 file rejected.
"""

import argparse
import sys
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from trading_bot_lab.market_data.csv_import import BarFileError, import_bar_csv
from trading_bot_lab.market_data.report_io import write_import_report

EXIT_OK = 0
EXIT_REJECTED = 1
EXIT_QUARANTINED = 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m trading_bot_lab.market_data")
    parser.add_argument("file", type=Path, help="canonical bar CSV (bar-csv/1)")
    parser.add_argument("--out", type=Path, required=True, help="directory for the outputs")
    parser.add_argument(
        "--availability-delay-seconds",
        type=Decimal,
        default=Decimal(0),
        help="seconds between bar close and availability (default 0)",
    )
    args = parser.parse_args(argv)
    delay_seconds: Decimal = args.availability_delay_seconds
    if not delay_seconds.is_finite() or delay_seconds < 0:
        parser.error("--availability-delay-seconds must be a non-negative number")

    try:
        result = import_bar_csv(
            args.file, availability_delay=timedelta(microseconds=int(delay_seconds * 10**6))
        )
    except BarFileError as error:
        print(f"REJECTED: {error}", file=sys.stderr)
        return EXIT_REJECTED

    write_import_report(result, args.out)
    report = result.report
    print(
        f"{report.file_name}: {report.bars_imported} bars imported, "
        f"{report.rows_quarantined} rows quarantined, {len(report.days)} symbol-days "
        f"-> {args.out}"
    )
    return EXIT_QUARANTINED if result.quarantined else EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
