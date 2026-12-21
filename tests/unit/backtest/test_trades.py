from datetime import UTC, timedelta
from decimal import Decimal

from trading_bot_lab.backtest.trades import build_trades
from trading_bot_lab.domain.orders import Fill
from trading_bot_lab.domain.trading import Direction, Side

from .builders import SESSION_OPEN, bar


def _fill(
    cid: str, side: Side, qty: int, price: str, fee: str, minute: int, symbol: str = "CSBR"
) -> Fill:
    at = SESSION_OPEN + timedelta(minutes=minute + 1)
    return Fill(f"{cid}-{minute}", cid, symbol, side, qty, Decimal(price), Decimal(fee), at)


LONG_FILLS = (
    _fill("e1", Side.BUY, 100, "5.00", "1.00", 1),
    _fill("t1", Side.SELL, 50, "5.20", "1.0150", 3),
    _fill("s1", Side.SELL, 50, "5.00", "1.0150", 5),
)
STOPS = {"e1": Decimal("4.80"), "e2": Decimal("5.50")}


def test_should_build_a_long_trade_with_two_exits() -> None:
    book = build_trades(LONG_FILLS, STOPS, bars=())

    (trade,) = book.closed
    assert trade.direction is Direction.LONG
    assert trade.quantity == 100
    assert trade.average_entry == Decimal("5.00")
    assert trade.average_exit == Decimal("5.10")
    assert trade.gross == Decimal("10.00")
    assert trade.fees == Decimal("3.03")
    assert trade.net == Decimal("6.97")
    assert trade.initial_risk == Decimal("20.00")
    assert trade.r_multiple == Decimal("0.3485")
    assert trade.entered_at == LONG_FILLS[0].filled_at
    assert trade.exited_at == LONG_FILLS[2].filled_at
    assert book.open == ()


def test_should_build_a_short_trade() -> None:
    fills = (
        _fill("e2", Side.SELL, 37, "5.20", "1.0000", 1),
        _fill("x2", Side.BUY, 37, "5.50", "1.0000", 2),
    )

    (trade,) = build_trades(fills, STOPS, bars=()).closed

    assert trade.direction is Direction.SHORT
    assert trade.gross == Decimal("-11.10")
    assert trade.r_multiple == Decimal("-1.1802")  # (-11.10 - 2.00) / (0.30 * 37)


def test_should_report_a_position_open_at_the_end_apart() -> None:
    book = build_trades(LONG_FILLS[:2], STOPS, bars=())

    assert book.closed == ()
    (still_open,) = book.open
    assert (still_open.quantity, still_open.held, still_open.fees) == (100, 50, Decimal("2.0150"))


def test_should_measure_excursions_from_the_bars_of_the_trade() -> None:
    bars = (
        bar(0, "5.40", "9.00", "1.00", "5.00"),  # before the entry: ignored
        bar(1, "5.00", "5.10", "4.90", "5.05"),  # entry bar
        bar(3, "5.05", "5.30", "5.00", "5.20"),
        bar(5, "5.10", "5.15", "5.00", "5.00"),  # exit bar
        bar(6, "5.00", "9.00", "1.00", "5.00"),  # after the exit: ignored
        bar(3, "1.00", "9.00", "0.50", "1.00", symbol="ABCD"),  # other symbol: ignored
    )

    (trade,) = build_trades(LONG_FILLS, STOPS, bars=bars).closed

    assert (trade.mae, trade.mfe) == (Decimal("0.10"), Decimal("0.30"))


def test_should_measure_short_excursions_mirrored() -> None:
    fills = (
        _fill("e2", Side.SELL, 10, "5.20", "1", 1),
        _fill("x2", Side.BUY, 10, "5.00", "1", 2),
    )
    bars = (bar(1, "5.20", "5.35", "5.10", "5.15"), bar(2, "5.15", "5.18", "4.95", "5.00"))

    (trade,) = build_trades(fills, STOPS, bars=bars).closed

    assert (trade.mae, trade.mfe) == (Decimal("0.15"), Decimal("0.25"))


def test_should_start_a_new_trade_after_the_position_is_flat() -> None:
    again = (
        _fill("e1", Side.BUY, 10, "5.00", "1", 10),
        _fill("s9", Side.SELL, 10, "5.10", "1", 11),
    )

    book = build_trades((*LONG_FILLS, *again), STOPS, bars=())

    assert [trade.quantity for trade in book.closed] == [100, 10]


def test_should_keep_symbols_apart() -> None:
    other = (
        _fill("e1", Side.BUY, 10, "3.00", "1", 2, symbol="ABCD"),
        _fill("s8", Side.SELL, 10, "3.10", "1", 4, symbol="ABCD"),
    )
    stops = STOPS | {"e1": Decimal("2.90")}

    book = build_trades((*LONG_FILLS, *other), stops, bars=())

    assert sorted(trade.symbol for trade in book.closed) == ["ABCD", "CSBR"]
    assert all(trade.exited_at.tzinfo is UTC for trade in book.closed)
