"""Builders for risk tests. Cost values are ASSUMPTIONS for tests, not approved costs."""

from datetime import UTC, date, datetime
from decimal import Decimal

from trading_bot_lab.domain.trading import (
    Direction,
    OrderIntent,
    OrderType,
    Origin,
    Purpose,
    Side,
)
from trading_bot_lab.risk.costs import CostEstimate
from trading_bot_lab.risk.limits import RiskLimits
from trading_bot_lab.risk.snapshot import OpenPosition, PendingClose, PendingEntry, RiskSnapshot

DECIDED_AT = datetime(2026, 12, 18, 14, 45, tzinfo=UTC)
SESSION_DAY = date(2026, 12, 18)

ASSUMED_COSTS = CostEstimate(
    commission_per_share=Decimal("0.005"),
    min_commission_per_order=Decimal("1.00"),
    adverse_slippage_bps=Decimal("10"),
    regulatory_fee_per_share_sold=Decimal("0.0002"),
    locate_cost_per_share=None,
)

ZERO_COSTS = CostEstimate(
    commission_per_share=Decimal(0),
    min_commission_per_order=Decimal(0),
    adverse_slippage_bps=Decimal(0),
    regulatory_fee_per_share_sold=Decimal(0),
    locate_cost_per_share=Decimal(0),
)

LIMITS = RiskLimits(
    max_risk_per_trade=Decimal("15.00"),
    daily_loss_limit=Decimal("35.00"),
    max_concurrent_symbols=2,
    max_symbol_price=Decimal("8.00"),
    max_gross_exposure_equity_multiple=Decimal("1.00"),
    max_position_equity_fraction=Decimal("0.25"),
)


def snapshot(**overrides: object) -> RiskSnapshot:
    fields: dict[str, object] = {
        "equity": Decimal("3000.00"),
        "session_day": SESSION_DAY,
        "realized_net_today": Decimal(0),
        "open_positions": (),
        "pending_entries": (),
        "pending_closes": (),
        "daily_loss_latched": False,
        "unknown_order_state": False,
        "data_stale": False,
    }
    fields.update(overrides)
    return RiskSnapshot(**fields)  # type: ignore[arg-type]


def long_position(
    symbol: str = "CSBR",
    quantity: int = 48,
    average_entry: str = "5.25",
    stop: str = "5.00",
    mark: str = "5.20",
) -> OpenPosition:
    return OpenPosition(
        symbol, Direction.LONG, quantity, Decimal(average_entry), Decimal(stop), Decimal(mark)
    )


def short_position(
    symbol: str = "ABCD",
    quantity: int = 50,
    average_entry: str = "4.00",
    stop: str = "4.20",
    mark: str = "4.10",
) -> OpenPosition:
    return OpenPosition(
        symbol, Direction.SHORT, quantity, Decimal(average_entry), Decimal(stop), Decimal(mark)
    )


def pending_entry(
    symbol: str = "WXYZ", quantity: int = 40, entry_price: str = "3.00", reserved: str = "10.00"
) -> PendingEntry:
    return PendingEntry(symbol, Direction.LONG, quantity, Decimal(entry_price), Decimal(reserved))


def pending_close(symbol: str = "CSBR", quantity: int = 10) -> PendingClose:
    return PendingClose(symbol, quantity)


def entry(
    *,
    symbol: str = "CSBR",
    side: Side = Side.BUY,
    quantity: int = 1000,
    order_type: OrderType = OrderType.LIMIT,
    limit_price: str | None = "5.25",
    stop_loss: str = "5.00",
) -> OrderIntent:
    return OrderIntent(
        client_order_id="run1-0001",
        symbol=symbol,
        side=side,
        purpose=Purpose.OPEN,
        quantity=quantity,
        order_type=order_type,
        limit_price=Decimal(limit_price) if limit_price is not None else None,
        stop_price=None,
        stop_loss=Decimal(stop_loss),
        origin=Origin.strategy("orb", "0.1.0", signal_id="sig-1"),
    )


def close(*, symbol: str = "CSBR", side: Side = Side.SELL, quantity: int = 30) -> OrderIntent:
    return OrderIntent(
        client_order_id="run1-0002",
        symbol=symbol,
        side=side,
        purpose=Purpose.CLOSE,
        quantity=quantity,
        order_type=OrderType.MARKET,
        limit_price=None,
        stop_price=None,
        stop_loss=None,
        origin=Origin.strategy("orb", "0.1.0"),
    )
