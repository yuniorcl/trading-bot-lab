"""Synthetic market bars for tests. Always labelled SYNTHETIC; never real data."""

from datetime import UTC, datetime
from decimal import Decimal

from trading_bot_lab.domain.market_bar import MarketBar, Timeframe

SYNTHETIC_FEED = "SYNTHETIC"
DEFAULT_OPEN_AT = datetime(2026, 3, 6, 14, 30, tzinfo=UTC)  # 09:30 ET, regular open


def synthetic_bar(
    *,
    symbol: str = "TEST",
    timeframe: Timeframe = Timeframe.ONE_MINUTE,
    open_at: datetime = DEFAULT_OPEN_AT,
    close_at: datetime | None = None,
    available_at: datetime | None = None,
    open: Decimal = Decimal("2.10"),
    high: Decimal = Decimal("2.25"),
    low: Decimal = Decimal("2.05"),
    close: Decimal = Decimal("2.20"),
    volume: int = 15000,
) -> MarketBar:
    """Build a valid bar; close_at and available_at default to open_at + timeframe."""
    resolved_close_at = close_at if close_at is not None else open_at + timeframe.duration
    return MarketBar(
        symbol=symbol,
        timeframe=timeframe,
        open_at=open_at,
        close_at=resolved_close_at,
        available_at=available_at if available_at is not None else resolved_close_at,
        open=open,
        high=high,
        low=low,
        close=close,
        volume=volume,
        feed=SYNTHETIC_FEED,
    )
