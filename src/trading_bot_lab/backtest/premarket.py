"""Conservative premarket execution, 04:00-09:30 ET (ADR-014, change premarket-session).

Hypotheses, not a broker's rules: MARKET becomes a capped marketable LIMIT, stops are mental
(never an order), and costs and volume share are the premarket ones.
"""

from dataclasses import dataclass, replace
from decimal import Decimal

from trading_bot_lab.config.models import CostAssumptions, PremarketAssumptions
from trading_bot_lab.domain.trading import (
    OrderIntent,
    OrderType,
    Side,
    round_down_to_increment,
    round_up_to_increment,
)
from trading_bot_lab.risk.costs import BPS, CostEstimate, cost_estimate

PREMARKET_REASON = "premarket execution is a hypothesis"


def premarket_reasons(execution: "PremarketExecution | None") -> tuple[str, ...]:
    """The manifest's not-certified reason for a run that simulated premarket (D7)."""
    return (PREMARKET_REASON,) if execution is not None else ()


class PremarketConfigError(ValueError):
    """A premarket assumption is unknown: no premarket run without it (fail closed)."""


@dataclass(frozen=True, slots=True)
class PremarketExecution:
    costs: CostEstimate
    participation_pct: Decimal
    limit_offset_bps: Decimal


def premarket_execution(
    costs: CostAssumptions, premarket: PremarketAssumptions
) -> PremarketExecution:
    """Regular explicit costs with the premarket spread, slippage, volume share and offset."""
    for field in type(premarket).model_fields:
        if getattr(premarket, field) is None:
            raise PremarketConfigError(f"premarket.{field} is unknown")
    participation = premarket.max_volume_participation_pct
    offset = premarket.marketable_limit_offset_bps
    estimate = cost_estimate(
        costs.model_copy(
            update={
                "spread_estimate_bps": premarket.spread_estimate_bps,
                "adverse_slippage_bps": premarket.adverse_slippage_bps,
            }
        )
    )
    if estimate is None or participation is None or offset is None:
        raise PremarketConfigError("premarket costs are unknown")
    return PremarketExecution(
        costs=estimate, participation_pct=participation, limit_offset_bps=offset
    )


def marketable_limit(side: Side, close: Decimal, offset_bps: Decimal) -> Decimal:
    """A limit past the close by the offset, on a valid tick: BUY rounded up, SELL down."""
    if side is Side.BUY:
        return round_up_to_increment(close * (1 + offset_bps / BPS))
    return round_down_to_increment(close * (1 - offset_bps / BPS))


def to_premarket(intent: OrderIntent, close: Decimal, execution: PremarketExecution) -> OrderIntent:
    """The order to submit on a premarket bar that closed at `close`."""
    if intent.order_type is OrderType.MARKET:
        price = marketable_limit(intent.side, close, execution.limit_offset_bps)
        return replace(intent, order_type=OrderType.LIMIT, limit_price=price)
    if intent.order_type in {OrderType.STOP, OrderType.STOP_LIMIT}:
        raise ValueError(f"{intent.client_order_id}: no stop orders in premarket; stops are mental")
    return intent
