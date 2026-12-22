from decimal import Decimal

import pytest

from trading_bot_lab.backtest.premarket import (
    PremarketConfigError,
    PremarketExecution,
    premarket_execution,
    to_premarket,
)
from trading_bot_lab.config.models import CostAssumptions, PremarketAssumptions
from trading_bot_lab.domain.trading import (
    OrderIntent,
    OrderType,
    Origin,
    Purpose,
    Side,
)

from .builders import COSTS

COST_ASSUMPTIONS = CostAssumptions(
    basis="hypothesis",
    commission_per_share=Decimal("0.005"),
    min_commission_per_order=Decimal("1.00"),
    regulatory_fee_per_share_sold=Decimal("0.0003"),
    spread_estimate_bps=Decimal("40"),
    adverse_slippage_bps=Decimal("10"),
    locate_cost_bps=Decimal("100"),
    max_volume_participation_pct=Decimal("10"),
)
PREMARKET = PremarketAssumptions(
    spread_estimate_bps=Decimal("80"),
    adverse_slippage_bps=Decimal("20"),
    max_volume_participation_pct=Decimal("5"),
    marketable_limit_offset_bps=Decimal("50"),
)
EXECUTION = PremarketExecution(
    costs=COSTS, participation_pct=Decimal("5"), limit_offset_bps=Decimal("50")
)


def _intent(side: Side, order_type: OrderType, purpose: Purpose = Purpose.CLOSE) -> OrderIntent:
    return OrderIntent(
        client_order_id="o1",
        symbol="CSBR",
        side=side,
        purpose=purpose,
        quantity=100,
        order_type=order_type,
        limit_price=Decimal("3.50") if order_type is OrderType.LIMIT else None,
        stop_price=Decimal("4.20") if order_type is OrderType.STOP else None,
        stop_loss=None,
        origin=Origin.manual(),
    )


def test_should_build_premarket_costs_from_the_premarket_spread_and_slippage() -> None:
    execution = premarket_execution(COST_ASSUMPTIONS, PREMARKET)

    assert execution.costs.adverse_slippage_bps == Decimal("60")  # 80 / 2 + 20
    assert execution.costs.commission_per_share == Decimal("0.005")
    assert execution.costs.locate_cost_bps == Decimal("100")
    assert (execution.participation_pct, execution.limit_offset_bps) == (Decimal(5), Decimal(50))


@pytest.mark.parametrize(
    "field",
    [
        "spread_estimate_bps",
        "adverse_slippage_bps",
        "max_volume_participation_pct",
        "marketable_limit_offset_bps",
    ],
)
def test_should_refuse_premarket_execution_when_an_assumption_is_unknown(field: str) -> None:
    unknown = PREMARKET.model_copy(update={field: None})

    with pytest.raises(PremarketConfigError, match=f"premarket.{field}"):
        premarket_execution(COST_ASSUMPTIONS, unknown)


def test_should_turn_a_sell_market_into_a_limit_below_the_close_rounded_down() -> None:
    order = to_premarket(_intent(Side.SELL, OrderType.MARKET), Decimal("4.00"), EXECUTION)

    assert (order.order_type, order.limit_price) == (OrderType.LIMIT, Decimal("3.98"))


def test_should_turn_a_buy_market_into_a_limit_above_the_close_rounded_up() -> None:
    order = to_premarket(_intent(Side.BUY, OrderType.MARKET), Decimal("4.01"), EXECUTION)

    assert order.limit_price == Decimal("4.04")  # 4.03005 up to the cent


def test_should_round_a_sub_dollar_premarket_limit_to_the_sub_penny_tick() -> None:
    order = to_premarket(_intent(Side.SELL, OrderType.MARKET), Decimal("0.5123"), EXECUTION)

    assert order.limit_price == Decimal("0.5097")  # 0.50973... down to 0.0001


def test_should_keep_a_limit_order_unchanged_in_premarket() -> None:
    intent = _intent(Side.BUY, OrderType.LIMIT)

    assert to_premarket(intent, Decimal("4.00"), EXECUTION) == intent


def test_should_refuse_to_translate_a_stop_order_in_premarket() -> None:
    with pytest.raises(ValueError, match="mental"):
        to_premarket(_intent(Side.BUY, OrderType.STOP), Decimal("4.00"), EXECUTION)
