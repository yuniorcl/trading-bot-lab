"""1m -> 5m aggregation without partial bars. Pure: no IO, no wall clock.

A 5m bar is final only when its bucket has closed, so it becomes available at the
bucket close (plus delay), never at the close of its last 1m bar. A bucket that ends
after the known data may still receive 1m bars and is not emitted. Missing 1m bars
mean no trades in that minute and are not filled.
"""

from collections.abc import Sequence
from datetime import datetime, timedelta

from trading_bot_lab.domain.market_bar import MarketBar, Timeframe

_TARGET = Timeframe.FIVE_MINUTES


class AggregationError(ValueError):
    pass


def aggregate_to_five_minutes(
    bars: Sequence[MarketBar],
    *,
    data_end: datetime,
    availability_delay: timedelta = timedelta(0),
) -> tuple[MarketBar, ...]:
    if data_end.tzinfo is None or data_end.utcoffset() != timedelta(0):
        raise AggregationError("data_end must be a UTC datetime")
    if not bars:
        return ()
    ordered = sorted(bars, key=lambda bar: bar.open_at)
    _require_one_series(ordered)

    buckets: dict[datetime, list[MarketBar]] = {}
    for bar in ordered:
        start = bar.open_at - timedelta(minutes=bar.open_at.minute % _TARGET.minutes)
        buckets.setdefault(start, []).append(bar)

    return tuple(
        _combine(start, members, availability_delay)
        for start, members in buckets.items()
        if start + _TARGET.duration <= data_end
    )


def _require_one_series(ordered: list[MarketBar]) -> None:
    first = ordered[0]
    previous: datetime | None = None
    for bar in ordered:
        if bar.timeframe is not Timeframe.ONE_MINUTE:
            raise AggregationError(f"only 1m bars can be aggregated, got {bar.timeframe}")
        if bar.symbol != first.symbol:
            raise AggregationError(f"mixed symbols: {first.symbol} and {bar.symbol}")
        if bar.feed != first.feed:
            raise AggregationError(f"mixed feeds: {first.feed} and {bar.feed}")
        if bar.open_at == previous:
            raise AggregationError(f"duplicate 1m bar at {bar.open_at.isoformat()}")
        previous = bar.open_at


def _combine(start: datetime, members: list[MarketBar], delay: timedelta) -> MarketBar:
    close_at = start + _TARGET.duration
    return MarketBar(
        symbol=members[0].symbol,
        timeframe=_TARGET,
        open_at=start,
        close_at=close_at,
        available_at=close_at + delay,
        open=members[0].open,
        high=max(bar.high for bar in members),
        low=min(bar.low for bar in members),
        close=members[-1].close,
        volume=sum(bar.volume for bar in members),
        feed=members[0].feed,
    )
