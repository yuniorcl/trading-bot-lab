"""CLI: validate a point-in-time watchlist (`watchlist/1`). Exit 0 valid, 1 rejected."""

import argparse
import sys
from pathlib import Path

from trading_bot_lab.market_data.watchlist import WatchlistError, load_watchlist

EXIT_OK = 0
EXIT_REJECTED = 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m trading_bot_lab.market_data.watchlist_cli")
    parser.add_argument("file", type=Path, help="watchlist CSV (watchlist/1)")
    args = parser.parse_args(argv)

    try:
        watchlist = load_watchlist(args.file)
    except WatchlistError as error:
        print(f"REJECTED {error.file_name}:", file=sys.stderr)
        for problem in error.problems:
            where = f"line {problem.line}: " if problem.line else ""
            print(f"  {where}{problem.reason}", file=sys.stderr)
        return EXIT_REJECTED
    except FileNotFoundError as error:
        print(f"REJECTED: {error}", file=sys.stderr)
        return EXIT_REJECTED

    entries = watchlist.entries
    days = {entry.trading_day for entry in entries}
    symbols = {entry.symbol for entry in entries}
    with_float = sum(1 for entry in entries if entry.float_info is not None)
    print(
        f"{watchlist.file_name}: {len(entries)} entries, {len(days)} trading days, "
        f"{len(symbols)} symbols, {with_float} with known float; sha256 {watchlist.sha256}"
    )
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
