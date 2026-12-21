"""Write synthetic canonical bar CSV files (bar-csv/1) for tests."""

from collections.abc import Iterable
from pathlib import Path

from trading_bot_lab.domain.market_bar import MarketBar

HEADER_LINE = "symbol,timeframe,open_at_utc,open,high,low,close,volume,feed"


def csv_row(bar: MarketBar, *, feed: str | None = None) -> str:
    """Canonical CSV row for a bar; `feed` overrides the bar's SYNTHETIC label in the row."""
    return ",".join(
        [
            bar.symbol,
            bar.timeframe.value,
            bar.open_at.isoformat(),
            str(bar.open),
            str(bar.high),
            str(bar.low),
            str(bar.close),
            str(bar.volume),
            feed if feed is not None else bar.feed,
        ]
    )


def write_csv(
    directory: Path,
    rows: Iterable[str],
    *,
    header: str = HEADER_LINE,
    name: str = "bars.csv",
) -> Path:
    path = directory / name
    path.write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")
    return path
