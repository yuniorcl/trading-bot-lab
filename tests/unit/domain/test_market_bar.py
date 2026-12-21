from datetime import UTC, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from trading_bot_lab.domain.market_bar import InvalidBarError, MarketBar, Timeframe

OPEN_AT = datetime(2026, 3, 6, 14, 30, tzinfo=UTC)


def _bar(**overrides: object) -> MarketBar:
    fields: dict[str, object] = {
        "symbol": "ABCD",
        "timeframe": Timeframe.ONE_MINUTE,
        "open_at": OPEN_AT,
        "close_at": OPEN_AT + timedelta(minutes=1),
        "available_at": OPEN_AT + timedelta(minutes=1),
        "open": Decimal("2.10"),
        "high": Decimal("2.25"),
        "low": Decimal("2.05"),
        "close": Decimal("2.20"),
        "volume": 15000,
        "feed": "TEST_FEED",
    }
    fields.update(overrides)
    return MarketBar(**fields)  # type: ignore[arg-type]


# --- Invariants -----------------------------------------------------------------------


def test_should_keep_exact_values_when_bar_is_valid() -> None:
    bar = _bar()

    assert bar.symbol == "ABCD"
    assert bar.open_at == OPEN_AT
    assert bar.close_at == datetime(2026, 3, 6, 14, 31, tzinfo=UTC)
    assert (bar.open, bar.high, bar.low, bar.close) == (
        Decimal("2.10"),
        Decimal("2.25"),
        Decimal("2.05"),
        Decimal("2.20"),
    )
    assert bar.volume == 15000


@pytest.mark.parametrize("field", ["open_at", "close_at", "available_at"])
def test_should_reject_bar_when_timestamp_is_naive(field: str) -> None:
    naive = {
        "open_at": datetime(2026, 3, 6, 14, 30),
        "close_at": datetime(2026, 3, 6, 14, 31),
        "available_at": datetime(2026, 3, 6, 14, 31),
    }[field]

    with pytest.raises(InvalidBarError, match=field):
        _bar(**{field: naive})


def test_should_reject_bar_when_timestamp_is_not_utc() -> None:
    eastern_open = OPEN_AT.astimezone(ZoneInfo("America/New_York"))

    with pytest.raises(InvalidBarError, match="open_at"):
        _bar(open_at=eastern_open)


@pytest.mark.parametrize(
    "overrides",
    [
        {"high": Decimal("2.15")},  # high below close
        {"low": Decimal("2.15")},  # low above open
        {"high": Decimal("2.00"), "low": Decimal("2.05")},  # high below low
    ],
)
def test_should_reject_bar_when_ohlc_is_inconsistent(overrides: dict[str, object]) -> None:
    with pytest.raises(InvalidBarError, match="OHLC"):
        _bar(**overrides)


@pytest.mark.parametrize(
    "overrides",
    [
        {"low": Decimal("0")},
        {"open": Decimal("-2.10")},
        {"volume": -1},
    ],
)
def test_should_reject_bar_when_price_is_not_positive_or_volume_is_negative(
    overrides: dict[str, object],
) -> None:
    with pytest.raises(InvalidBarError):
        _bar(**overrides)


def test_should_reject_bar_when_price_is_float() -> None:
    with pytest.raises(InvalidBarError, match="Decimal"):
        _bar(close=2.20)


@pytest.mark.parametrize("symbol", ["", "abcd", "AB CD"])
def test_should_reject_bar_when_symbol_is_invalid(symbol: str) -> None:
    with pytest.raises(InvalidBarError, match="symbol"):
        _bar(symbol=symbol)


def test_should_reject_bar_when_feed_is_empty() -> None:
    with pytest.raises(InvalidBarError, match="feed"):
        _bar(feed="")


# --- Timeframe ------------------------------------------------------------------------


@pytest.mark.parametrize("timeframe", ["1m", "15m", None])
def test_should_reject_bar_when_timeframe_is_not_a_timeframe(timeframe: object) -> None:
    with pytest.raises(InvalidBarError, match="timeframe"):
        _bar(timeframe=timeframe)


def test_should_reject_bar_when_close_does_not_match_timeframe_duration() -> None:
    with pytest.raises(InvalidBarError, match="close_at"):
        _bar(close_at=OPEN_AT + timedelta(minutes=2), available_at=OPEN_AT + timedelta(minutes=2))


def test_should_reject_bar_when_five_minute_bar_is_misaligned() -> None:
    misaligned_open = datetime(2026, 3, 6, 14, 32, tzinfo=UTC)

    with pytest.raises(InvalidBarError, match="aligned"):
        _bar(
            timeframe=Timeframe.FIVE_MINUTES,
            open_at=misaligned_open,
            close_at=misaligned_open + timedelta(minutes=5),
            available_at=misaligned_open + timedelta(minutes=5),
        )


def test_should_reject_bar_when_open_has_seconds() -> None:
    with pytest.raises(InvalidBarError, match="aligned"):
        _bar(
            open_at=OPEN_AT + timedelta(seconds=30),
            close_at=OPEN_AT + timedelta(minutes=1, seconds=30),
            available_at=OPEN_AT + timedelta(minutes=1, seconds=30),
        )


def test_should_reject_bar_when_available_before_close() -> None:
    with pytest.raises(InvalidBarError, match="available_at"):
        _bar(available_at=OPEN_AT + timedelta(seconds=59))


def test_should_keep_late_availability_when_feed_is_delayed() -> None:
    delayed = OPEN_AT + timedelta(minutes=1, seconds=3)

    assert _bar(available_at=delayed).available_at == delayed


def test_should_accept_aligned_five_minute_bar() -> None:
    bar = _bar(
        timeframe=Timeframe.FIVE_MINUTES,
        close_at=OPEN_AT + timedelta(minutes=5),
        available_at=OPEN_AT + timedelta(minutes=5),
    )

    assert bar.timeframe.duration == timedelta(minutes=5)


# --- Availability (no lookahead) ------------------------------------------------------


def test_should_not_be_available_when_decision_is_before_availability() -> None:
    bar = _bar()

    assert not bar.is_available_at(datetime(2026, 3, 6, 14, 30, 59, tzinfo=UTC))


def test_should_be_available_when_decision_is_at_availability() -> None:
    bar = _bar()

    assert bar.is_available_at(datetime(2026, 3, 6, 14, 31, tzinfo=UTC))


def test_should_not_be_available_when_feed_delay_has_not_elapsed() -> None:
    bar = _bar(available_at=OPEN_AT + timedelta(minutes=1, seconds=3))

    assert not bar.is_available_at(datetime(2026, 3, 6, 14, 31, 2, tzinfo=UTC))
    assert bar.is_available_at(datetime(2026, 3, 6, 14, 31, 3, tzinfo=UTC))


def test_should_reject_availability_check_when_decision_time_is_naive() -> None:
    with pytest.raises(InvalidBarError, match="as_of"):
        _bar().is_available_at(datetime(2026, 3, 6, 14, 31))
