"""Fill model scenarios. Repository costs: adverse 30 bps, commission 0.005 (min 1.00),
regulatory fee 0.0003 per share sold, locate 100 bps; participation 10 %."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from trading_bot_lab.backtest.fill_model import FillModelError, fill_orders
from trading_bot_lab.domain.market_bar import MarketBar, Timeframe
from trading_bot_lab.domain.orders import Fill, Order, OrderStatus
from trading_bot_lab.domain.trading import (
    Decision,
    OrderIntent,
    OrderType,
    Origin,
    Purpose,
    RiskDecision,
    Side,
)
from trading_bot_lab.risk.costs import CostEstimate

COSTS = CostEstimate(
    commission_per_share=Decimal("0.005"),
    min_commission_per_order=Decimal("1.00"),
    adverse_slippage_bps=Decimal("30"),
    regulatory_fee_per_share_sold=Decimal("0.0003"),
    locate_cost_bps=Decimal("100"),
)
PARTICIPATION = Decimal("10")
BAR_OPEN = datetime(2026, 12, 18, 14, 47, tzinfo=UTC)
SUBMITTED_AT = BAR_OPEN - timedelta(seconds=30)


def _bar(volume: int = 10000, open_at: datetime = BAR_OPEN, symbol: str = "CSBR") -> MarketBar:
    return MarketBar(
        symbol=symbol,
        timeframe=Timeframe.ONE_MINUTE,
        open_at=open_at,
        close_at=open_at + timedelta(minutes=1),
        available_at=open_at + timedelta(minutes=1),
        open=Decimal("5.30"),
        high=Decimal("5.40"),
        low=Decimal("5.10"),
        close=Decimal("5.20"),
        volume=volume,
        feed="sip",
    )


def _order(
    side: Side,
    order_type: OrderType,
    quantity: int = 100,
    *,
    price: str | None = None,
    purpose: Purpose | None = None,
    client_order_id: str = "run1-0001",
    submitted_at: datetime = SUBMITTED_AT,
    accept: bool = True,
) -> Order:
    purpose = purpose or (Purpose.OPEN if side is Side.BUY else Purpose.CLOSE)
    limit = (
        Decimal(price) if price and order_type in {OrderType.LIMIT, OrderType.STOP_LIMIT} else None
    )
    stop = (
        Decimal(price) if price and order_type in {OrderType.STOP, OrderType.STOP_LIMIT} else None
    )
    stop_loss = None
    if purpose is Purpose.OPEN:
        stop_loss = Decimal("5.00") if side is Side.BUY else Decimal("5.60")
    intent = OrderIntent(
        client_order_id=client_order_id,
        symbol="CSBR",
        side=side,
        purpose=purpose,
        quantity=quantity,
        order_type=order_type,
        limit_price=limit,
        stop_price=stop,
        stop_loss=stop_loss,
        origin=Origin.manual(),
    )
    decision = RiskDecision(client_order_id, submitted_at, Decision.ALLOW, quantity, quantity, ())
    order = Order.submit(intent, decision, submitted_at)
    return order.transition_to(OrderStatus.ACCEPTED) if accept else order


def _fill(order: Order, bar: MarketBar | None = None) -> Fill | None:
    fills = fill_orders((order,), bar or _bar(), costs=COSTS, participation_pct=PARTICIPATION)
    assert len(fills) <= 1
    return fills[0] if fills else None


# --- Market -----------------------------------------------------------------------------------


def test_should_fill_a_market_buy_at_the_open_with_adverse_cost() -> None:
    fill = _fill(_order(Side.BUY, OrderType.MARKET))

    assert fill is not None
    assert (fill.quantity, fill.price, fill.commission) == (
        100,
        Decimal("5.31590"),
        Decimal("1.00"),
    )
    assert fill.side is Side.BUY


def test_should_fill_a_market_sell_at_the_open_minus_adverse_cost() -> None:
    fill = _fill(_order(Side.SELL, OrderType.MARKET))

    assert fill is not None
    assert fill.price == Decimal("5.28410")
    assert fill.commission == Decimal("1.00") + Decimal("0.0300")


# --- Limit ------------------------------------------------------------------------------------


def test_should_fill_a_buy_limit_at_the_limit_when_traded_through() -> None:
    fill = _fill(_order(Side.BUY, OrderType.LIMIT, price="5.20"))

    assert fill is not None
    assert fill.price == Decimal("5.20")


def test_should_not_fill_a_limit_that_is_only_touched() -> None:
    assert _fill(_order(Side.BUY, OrderType.LIMIT, price="5.10")) is None
    assert _fill(_order(Side.SELL, OrderType.LIMIT, price="5.40")) is None


def test_should_fill_a_sell_limit_traded_through_at_the_limit() -> None:
    fill = _fill(_order(Side.SELL, OrderType.LIMIT, price="5.35"))

    assert fill is not None
    assert fill.price == Decimal("5.35")


def test_should_fill_a_marketable_sell_limit_at_the_open_minus_adverse_cost() -> None:
    fill = _fill(_order(Side.SELL, OrderType.LIMIT, price="5.25"))

    assert fill is not None
    assert fill.price == Decimal("5.28410")


def test_should_cap_a_marketable_limit_at_its_limit() -> None:
    fill = _fill(_order(Side.SELL, OrderType.LIMIT, price="5.29"))  # open - cost = 5.2841 < 5.29

    assert fill is not None
    assert fill.price == Decimal("5.29")


def test_should_cap_a_marketable_buy_limit_at_its_limit() -> None:
    fill = _fill(_order(Side.BUY, OrderType.LIMIT, price="5.31"))  # open + cost = 5.3159 > 5.31

    assert fill is not None
    assert fill.price == Decimal("5.31")


# --- Stop -------------------------------------------------------------------------------------


def test_should_fill_a_sell_stop_with_adverse_cost_when_reached() -> None:
    fill = _fill(_order(Side.SELL, OrderType.STOP, price="5.15"))

    assert fill is not None
    assert fill.price == Decimal("5.13455")


def test_should_fill_a_sell_stop_at_the_open_when_the_bar_gaps_through() -> None:
    fill = _fill(_order(Side.SELL, OrderType.STOP, price="5.40"))

    assert fill is not None
    assert fill.price == Decimal("5.28410")


def test_should_fill_a_buy_stop_with_adverse_cost_when_reached() -> None:
    fill = _fill(_order(Side.BUY, OrderType.STOP, price="5.35"))

    assert fill is not None
    assert fill.price == Decimal("5.35") + Decimal("5.35") * Decimal("0.003")


def test_should_fill_a_buy_stop_at_the_open_when_the_bar_gaps_through() -> None:
    fill = _fill(_order(Side.BUY, OrderType.STOP, price="5.25"))

    assert fill is not None
    assert fill.price == Decimal("5.31590")


def test_should_not_fill_a_stop_that_is_not_reached() -> None:
    assert _fill(_order(Side.SELL, OrderType.STOP, price="5.05")) is None
    assert _fill(_order(Side.BUY, OrderType.STOP, price="5.45")) is None


def test_should_refuse_a_stop_limit_order() -> None:
    with pytest.raises(FillModelError, match="STOP_LIMIT"):
        _fill(_order(Side.SELL, OrderType.STOP_LIMIT, price="5.15"))


# --- Participation and ordering ---------------------------------------------------------------


def test_should_fill_only_the_participation_share_of_the_volume() -> None:
    fill = _fill(_order(Side.BUY, OrderType.MARKET), _bar(volume=500))

    assert fill is not None
    assert fill.quantity == 50


def test_should_give_the_volume_to_the_stop_first() -> None:
    limit = _order(Side.SELL, OrderType.LIMIT, 40, price="5.25", client_order_id="run1-0001")
    stop = _order(Side.SELL, OrderType.STOP, 40, price="5.15", client_order_id="run1-0002")

    fills = fill_orders(
        (limit, stop), _bar(volume=500), costs=COSTS, participation_pct=PARTICIPATION
    )

    assert [(f.client_order_id, f.quantity) for f in fills] == [
        ("run1-0002", 40),
        ("run1-0001", 10),
    ]


def test_should_fill_nothing_on_a_bar_without_volume() -> None:
    assert _fill(_order(Side.BUY, OrderType.MARKET), _bar(volume=0)) is None


def test_should_fill_nothing_when_the_participation_rounds_to_zero() -> None:
    assert _fill(_order(Side.BUY, OrderType.MARKET), _bar(volume=9)) is None


def test_should_fill_only_the_remaining_quantity() -> None:
    order = _order(Side.BUY, OrderType.MARKET, 300)
    order = order.apply_fill(
        Fill("pre", "run1-0001", "CSBR", Side.BUY, 50, Decimal("5.30"), Decimal("1.00"), BAR_OPEN)
    )

    fill = _fill(order)

    assert fill is not None
    assert fill.quantity == 250


# --- Fees -------------------------------------------------------------------------------------


def test_should_charge_regulatory_fee_and_locate_on_a_short_entry() -> None:
    fill = _fill(_order(Side.SELL, OrderType.MARKET, purpose=Purpose.OPEN))

    assert fill is not None
    assert fill.price == Decimal("5.28410")
    assert fill.commission == Decimal("6.3141")


def test_should_charge_only_the_commission_increase_on_a_later_partial_fill() -> None:
    order = _order(Side.BUY, OrderType.MARKET, 300)
    order = order.apply_fill(
        Fill("pre", "run1-0001", "CSBR", Side.BUY, 50, Decimal("5.30"), Decimal("1.00"), BAR_OPEN)
    )

    fill = _fill(order)

    assert fill is not None
    assert fill.commission == Decimal("0.50")


def test_should_charge_no_locate_on_a_buy_to_cover() -> None:
    fill = _fill(_order(Side.BUY, OrderType.MARKET, purpose=Purpose.CLOSE))

    assert fill is not None
    assert fill.commission == Decimal("1.00")


# --- Time, identity and inputs ----------------------------------------------------------------


def test_should_stamp_the_fill_at_the_bar_close_with_a_deterministic_id() -> None:
    fill = _fill(_order(Side.BUY, OrderType.MARKET))

    assert fill is not None
    assert fill.fill_id == "run1-0001-20261218T1447"
    assert fill.filled_at == datetime(2026, 12, 18, 14, 48, tzinfo=UTC)
    assert (fill.client_order_id, fill.symbol) == ("run1-0001", "CSBR")


def test_should_accept_a_bar_that_opens_exactly_at_submission() -> None:
    assert _fill(_order(Side.BUY, OrderType.MARKET, submitted_at=BAR_OPEN)) is not None


def test_should_refuse_a_bar_that_opened_before_the_submission() -> None:
    order = _order(Side.BUY, OrderType.MARKET, submitted_at=BAR_OPEN + timedelta(seconds=1))

    with pytest.raises(FillModelError, match="before"):
        _fill(order)


def test_should_refuse_an_order_for_another_symbol() -> None:
    with pytest.raises(FillModelError, match="ABCD"):
        _fill(_order(Side.BUY, OrderType.MARKET), _bar(symbol="ABCD"))


@pytest.mark.parametrize(
    "status", [OrderStatus.SUBMIT_PENDING, OrderStatus.CANCELLED, OrderStatus.UNKNOWN]
)
def test_should_refuse_an_order_that_is_not_working(status: OrderStatus) -> None:
    order = _order(Side.BUY, OrderType.MARKET, accept=status is OrderStatus.CANCELLED)
    if status is not OrderStatus.SUBMIT_PENDING:
        order = order.transition_to(status)

    with pytest.raises(FillModelError, match=str(status)):
        _fill(order)


@pytest.mark.parametrize("participation", [Decimal(0), Decimal("100.1"), Decimal("NaN"), 10])
def test_should_refuse_an_invalid_participation(participation: object) -> None:
    with pytest.raises(FillModelError, match="participation"):
        fill_orders(
            (_order(Side.BUY, OrderType.MARKET),),
            _bar(),
            costs=COSTS,
            participation_pct=participation,  # type: ignore[arg-type]
        )


def test_should_refuse_to_fill_without_costs() -> None:
    with pytest.raises(FillModelError, match="costs"):
        fill_orders(
            (_order(Side.BUY, OrderType.MARKET),),
            _bar(),
            costs=None,
            participation_pct=PARTICIPATION,
        )


def test_should_return_nothing_for_no_orders() -> None:
    assert fill_orders((), _bar(), costs=COSTS, participation_pct=PARTICIPATION) == ()


def test_should_load_the_approved_participation_from_the_repository_config() -> None:
    from trading_bot_lab.config import load_lab_config

    from ..config.test_loader import REPOSITORY_CONFIG_DIR

    assert load_lab_config(
        REPOSITORY_CONFIG_DIR
    ).backtest.costs.max_volume_participation_pct == Decimal("10")
