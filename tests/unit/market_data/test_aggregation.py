from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from tests.fixtures.bars import synthetic_bar
from trading_bot_lab.domain.market_bar import MarketBar, Timeframe
from trading_bot_lab.market_data.aggregation import AggregationError, aggregate_to_five_minutes

T1430 = datetime(2026, 3, 6, 14, 30, tzinfo=UTC)


def _m(minute: int, **overrides: object) -> MarketBar:
    return synthetic_bar(open_at=T1430 + timedelta(minutes=minute), **overrides)  # type: ignore[arg-type]


def test_should_combine_ohlcv_when_bucket_is_full() -> None:
    bars = [
        _m(
            0,
            open=Decimal("2.00"),
            high=Decimal("2.10"),
            low=Decimal("1.95"),
            close=Decimal("2.05"),
            volume=100,
        ),
        _m(
            1,
            open=Decimal("2.05"),
            high=Decimal("2.40"),
            low=Decimal("2.00"),
            close=Decimal("2.30"),
            volume=200,
        ),
        _m(
            2,
            open=Decimal("2.30"),
            high=Decimal("2.35"),
            low=Decimal("1.90"),
            close=Decimal("2.00"),
            volume=300,
        ),
        _m(
            3,
            open=Decimal("2.00"),
            high=Decimal("2.10"),
            low=Decimal("1.98"),
            close=Decimal("2.08"),
            volume=400,
        ),
        _m(
            4,
            open=Decimal("2.08"),
            high=Decimal("2.20"),
            low=Decimal("2.01"),
            close=Decimal("2.15"),
            volume=500,
        ),
    ]

    (five,) = aggregate_to_five_minutes(bars, data_end=T1430 + timedelta(minutes=5))

    assert five.timeframe is Timeframe.FIVE_MINUTES
    assert (five.open_at, five.close_at) == (T1430, T1430 + timedelta(minutes=5))
    assert (five.open, five.high, five.low, five.close) == (
        Decimal("2.00"),
        Decimal("2.40"),
        Decimal("1.90"),
        Decimal("2.15"),
    )
    assert five.volume == 1500
    assert (five.symbol, five.feed) == (bars[0].symbol, bars[0].feed)


def test_should_build_bar_from_single_minute_when_bucket_is_sparse() -> None:
    lone = _m(2)

    (five,) = aggregate_to_five_minutes([lone], data_end=T1430 + timedelta(hours=1))

    assert five.open_at == T1430
    assert (five.open, five.close, five.volume) == (lone.open, lone.close, lone.volume)


def test_should_not_emit_bucket_when_data_ends_before_its_close() -> None:
    bars = [_m(i) for i in range(4)]

    assert aggregate_to_five_minutes(bars, data_end=T1430 + timedelta(minutes=4)) == ()


def test_should_make_bar_available_at_bucket_close_when_last_minute_is_early() -> None:
    (five,) = aggregate_to_five_minutes(
        [_m(0), _m(1)],
        data_end=T1430 + timedelta(minutes=10),
        availability_delay=timedelta(seconds=2),
    )

    assert five.available_at == T1430 + timedelta(minutes=5, seconds=2)


def test_should_emit_one_bar_per_bucket_in_order_when_spanning_buckets() -> None:
    bars = [_m(7), _m(0), _m(12)]

    result = aggregate_to_five_minutes(bars, data_end=T1430 + timedelta(minutes=15))

    assert [bar.open_at for bar in result] == [
        T1430,
        T1430 + timedelta(minutes=5),
        T1430 + timedelta(minutes=10),
    ]


def test_should_return_nothing_when_input_is_empty() -> None:
    assert aggregate_to_five_minutes([], data_end=T1430) == ()


@pytest.mark.parametrize(
    "bars",
    [
        [_m(0), synthetic_bar(symbol="OTHER", open_at=T1430 + timedelta(minutes=1))],
        [_m(0), _m(0)],
        [synthetic_bar(timeframe=Timeframe.FIVE_MINUTES, open_at=T1430)],
    ],
    ids=["mixed-symbols", "duplicate-minute", "not-1m"],
)
def test_should_reject_input_when_it_is_not_one_series_of_1m_bars(bars: list[MarketBar]) -> None:
    with pytest.raises(AggregationError):
        aggregate_to_five_minutes(bars, data_end=T1430 + timedelta(hours=1))


def test_should_reject_input_when_feeds_are_mixed() -> None:
    other_feed = MarketBar(
        symbol="TEST",
        timeframe=Timeframe.ONE_MINUTE,
        open_at=T1430 + timedelta(minutes=1),
        close_at=T1430 + timedelta(minutes=2),
        available_at=T1430 + timedelta(minutes=2),
        open=Decimal("2.10"),
        high=Decimal("2.25"),
        low=Decimal("2.05"),
        close=Decimal("2.20"),
        volume=1,
        feed="IEX",
    )

    with pytest.raises(AggregationError, match="feed"):
        aggregate_to_five_minutes([_m(0), other_feed], data_end=T1430 + timedelta(hours=1))


def test_should_reject_data_end_when_not_utc() -> None:
    with pytest.raises(AggregationError, match="UTC"):
        aggregate_to_five_minutes([_m(0)], data_end=datetime(2026, 3, 6, 15, 0))
