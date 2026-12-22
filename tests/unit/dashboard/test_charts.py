from datetime import UTC, datetime, timedelta
from decimal import Decimal

from trading_bot_lab.dashboard.charts import equity_figure, price_figure
from trading_bot_lab.dashboard.runs import EquityRow, FillRow, OrderRow
from trading_bot_lab.domain.market_bar import Timeframe

from ..strategies.test_lower_high_short import PATTERN, _bars

BARS = _bars([*PATTERN, ("5.45", "5.50", "5.30", "5.35")] + [("5.35", "5.40", "5.20", "5.30")] * 10)
OPEN = datetime(2026, 12, 18, 14, 30, tzinfo=UTC)


def _at(minute: int) -> datetime:
    return OPEN + timedelta(minutes=minute)


def _local(minute: int) -> datetime:
    return datetime(2026, 12, 18, 9, 30) + timedelta(minutes=minute)


def _order(
    cid: str,
    purpose: str,
    side: str,
    order_type: str,
    *,
    origin: str = "STRATEGY",
    submitted: int = 10,
    ended: int | None = None,
    stop: str | None = None,
    limit: str | None = None,
) -> OrderRow:
    return OrderRow(
        client_order_id=cid, symbol="CSBR", purpose=purpose, side=side, order_type=order_type,
        quantity=28, filled_quantity=0, limit_price=Decimal(limit) if limit else None,
        stop_price=Decimal(stop) if stop else None,
        stop_loss=Decimal("5.81") if purpose == "OPEN" else None,
        status="CANCELLED", submitted_at=_at(submitted),
        ended_at=_at(ended) if ended is not None else None,
        origin=origin, strategy_id="lower_high_short",
    )  # fmt: skip


ORDERS = (
    _order("e1", "OPEN", "SELL", "MARKET"),
    _order("s1", "CLOSE", "BUY", "STOP", submitted=11, ended=20, stop="5.81"),
    _order("t1", "CLOSE", "BUY", "LIMIT", submitted=12, ended=None, limit="5.07"),
    _order("m1", "OPEN", "BUY", "MARKET", origin="MANUAL", submitted=15),
)
FILLS = (FillRow("f1", "e1", "CSBR", "SELL", 28, Decimal("5.18440"), Decimal("2.5"), _at(11)),)


def _trace(figure: object, name: str) -> object:
    matches = [t for t in figure.data if t.name == name]  # type: ignore[attr-defined]
    assert matches, f"no trace named {name}: {[t.name for t in figure.data]}"  # type: ignore[attr-defined]
    return matches[0]


def test_should_draw_candles_and_the_session_vwap() -> None:
    figure = price_figure(BARS, orders=ORDERS, fills=FILLS, timeframe=Timeframe.ONE_MINUTE)

    candles = _trace(figure, "CSBR 1m")
    assert len(candles.x) == len(BARS)  # type: ignore[attr-defined]
    assert candles.x[0] == _local(0)  # type: ignore[attr-defined]
    vwap = _trace(figure, "VWAP")
    assert len(vwap.y) == len(BARS)  # type: ignore[attr-defined]


def test_should_mark_entries_by_origin_fills_and_stop_segments() -> None:
    figure = price_figure(BARS, orders=ORDERS, fills=FILLS, timeframe=Timeframe.ONE_MINUTE)

    bot = _trace(figure, "Entrada bot")
    assert list(bot.x) == [_local(10)]  # type: ignore[attr-defined]
    assert _trace(figure, "Entrada manual").x == (_local(15),)  # type: ignore[attr-defined]
    fills = _trace(figure, "Fills")
    assert (list(fills.x), list(fills.y)) == ([_local(11)], [5.1844])  # type: ignore[attr-defined]
    assert "5.18440" in fills.hovertext[0]  # type: ignore[attr-defined]
    stop = _trace(figure, "Stop s1")
    assert (list(stop.x), list(stop.y)) == ([_local(11), _local(20)], [5.81, 5.81])  # type: ignore[attr-defined]


def test_should_draw_a_still_working_target_to_the_last_bar() -> None:
    figure = price_figure(BARS, orders=ORDERS, fills=FILLS, timeframe=Timeframe.ONE_MINUTE)

    target = _trace(figure, "Objetivo t1")
    assert list(target.x) == [_local(12), _local(len(BARS))]  # type: ignore[attr-defined]


def test_should_note_when_orders_are_not_available() -> None:
    figure = price_figure(BARS, orders=None, fills=FILLS, timeframe=Timeframe.ONE_MINUTE)

    names = [t.name for t in figure.data]
    assert "Fills" in names
    assert not any(name.startswith("Stop") for name in names)
    assert any("orders.csv" in a.text for a in figure.layout.annotations)


def test_should_aggregate_to_five_minutes() -> None:
    figure = price_figure(BARS, orders=ORDERS, fills=FILLS, timeframe=Timeframe.FIVE_MINUTES)

    candles = _trace(figure, "CSBR 5m")
    assert len(candles.x) == 5  # type: ignore[attr-defined]


def test_should_draw_the_equity_curve() -> None:
    rows = (
        EquityRow(_at(1), Decimal(0), Decimal(0), Decimal("3000")),
        EquityRow(_at(2), Decimal("-2.5"), Decimal("1.2"), Decimal("2998.7")),
    )

    figure = equity_figure(rows)

    line = _trace(figure, "Equity (simulada)")
    assert list(line.y) == [3000.0, 2998.7]  # type: ignore[attr-defined]
