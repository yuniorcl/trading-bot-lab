"""Conservative fills of working orders on one closed bar (change fill-model, D1-D7).

Spread and slippage go into the fill price (adverse cost, as risk estimates it); every
other explicit cost goes into `Fill.commission`.
"""

from collections.abc import Sequence
from decimal import Decimal

from trading_bot_lab.domain.market_bar import MarketBar
from trading_bot_lab.domain.orders import Fill, Order, OrderStatus
from trading_bot_lab.domain.trading import OrderType, Purpose, Side
from trading_bot_lab.risk.costs import CostEstimate

_WORKING = frozenset({OrderStatus.ACCEPTED, OrderStatus.PARTIALLY_FILLED})
_FIRST = frozenset({OrderType.STOP, OrderType.MARKET})  # conservative_stop_first (D4)
HUNDRED = Decimal(100)


class FillModelError(ValueError):
    """The inputs cannot be simulated without guessing; nothing was filled."""


def fill_orders(
    orders: Sequence[Order],
    bar: MarketBar,
    *,
    costs: CostEstimate | None,
    participation_pct: Decimal,
) -> tuple[Fill, ...]:
    """Fills of `orders` on `bar`, stops and market orders first, sharing the volume budget."""
    if costs is None:
        raise FillModelError("costs are unknown: no simulated fill without an approved estimate")
    _require_participation(participation_pct)
    for order in orders:
        _require_fillable(order, bar)
    budget = int(bar.volume * participation_pct / HUNDRED)
    ranked = sorted(orders, key=lambda order: order.intent.order_type not in _FIRST)
    fills: list[Fill] = []
    for order in ranked:
        if budget <= 0:
            break
        price = _fill_price(order, bar, costs)
        if price is None:
            continue
        quantity = min(order.remaining_quantity, budget)
        budget -= quantity
        fills.append(_fill(order, bar, costs, quantity, price))
    return tuple(fills)


def _fill_price(order: Order, bar: MarketBar, costs: CostEstimate) -> Decimal | None:
    intent = order.intent
    buy = intent.side is Side.BUY

    def adverse(price: Decimal) -> Decimal:
        return price + costs.slippage(price) if buy else price - costs.slippage(price)

    if intent.order_type is OrderType.MARKET:
        return adverse(bar.open)
    if intent.order_type is OrderType.LIMIT:
        limit = intent.limit_price
        if limit is None:  # guaranteed by OrderIntent; kept for the type checker
            raise FillModelError(f"{intent.client_order_id}: LIMIT without limit_price")
        if (bar.open <= limit) if buy else (bar.open >= limit):  # marketable at the open
            return min(adverse(bar.open), limit) if buy else max(adverse(bar.open), limit)
        traded_through = bar.low < limit if buy else bar.high > limit
        return limit if traded_through else None
    if intent.order_type is OrderType.STOP:
        stop = intent.stop_price
        if stop is None:  # guaranteed by OrderIntent; kept for the type checker
            raise FillModelError(f"{intent.client_order_id}: STOP without stop_price")
        if (bar.open >= stop) if buy else (bar.open <= stop):  # gap through the stop
            return adverse(bar.open)
        reached = bar.high >= stop if buy else bar.low <= stop
        return adverse(stop) if reached else None
    raise FillModelError(f"{intent.client_order_id}: {intent.order_type} is not supported yet")


def _fill(order: Order, bar: MarketBar, costs: CostEstimate, quantity: int, price: Decimal) -> Fill:
    intent = order.intent
    before = order.filled_quantity
    fees = (
        costs.commission(before + quantity) - costs.commission(before)
        if before
        else costs.commission(quantity)
    )
    if intent.side is Side.SELL:
        fees += costs.regulatory_fee_per_share_sold * quantity
        if intent.purpose is Purpose.OPEN:
            fees += costs.locate(price) * quantity
    return Fill(
        fill_id=f"{intent.client_order_id}-{bar.open_at:%Y%m%dT%H%M}",
        client_order_id=intent.client_order_id,
        symbol=intent.symbol,
        side=intent.side,
        quantity=quantity,
        price=price,
        commission=fees,
        filled_at=bar.close_at,
    )


def _require_fillable(order: Order, bar: MarketBar) -> None:
    intent = order.intent
    if intent.symbol != bar.symbol:
        raise FillModelError(
            f"{intent.client_order_id} is for {intent.symbol}, the bar is for {bar.symbol}"
        )
    if order.status not in _WORKING:
        raise FillModelError(f"{intent.client_order_id} is {order.status}, not a working order")
    if bar.open_at < order.submitted_at:
        raise FillModelError(
            f"bar opened at {bar.open_at.isoformat()}, before {intent.client_order_id} was "
            f"submitted at {order.submitted_at.isoformat()} (lookahead)"
        )
    if intent.order_type is OrderType.STOP_LIMIT:
        raise FillModelError(f"{intent.client_order_id}: STOP_LIMIT is not supported yet")


def _require_participation(value: object) -> None:
    if not isinstance(value, Decimal) or not value.is_finite() or not 0 < value <= HUNDRED:
        raise FillModelError(f"participation must be a Decimal in (0, 100], got {value!r}")
