"""Builders for ledger tests. Risk numbers mirror the worked example (assumed costs)."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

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
from trading_bot_lab.ledger.ledger import ExecutionLedger
from trading_bot_lab.risk.policy import BindingCap, RiskAssessment, SizingBreakdown

DAY = date(2026, 12, 18)
DECIDED_AT = datetime(2026, 12, 18, 14, 45, tzinfo=UTC)
SUBMITTED_AT = DECIDED_AT + timedelta(milliseconds=5)
PER_SHARE = Decimal("0.27045")
FIXED = Decimal("2.00")
EQUITY = Decimal("3000.00")


def ledger() -> ExecutionLedger:
    return ExecutionLedger(initial_equity=EQUITY, session_day=DAY)


def entry_intent(
    client_order_id: str = "e1", symbol: str = "CSBR", side: Side = Side.BUY, quantity: int = 48
) -> OrderIntent:
    stop = Decimal("5.00") if side is Side.BUY else Decimal("5.50")
    return OrderIntent(
        client_order_id=client_order_id,
        symbol=symbol,
        side=side,
        purpose=Purpose.OPEN,
        quantity=quantity,
        order_type=OrderType.LIMIT,
        limit_price=Decimal("5.25"),
        stop_price=None,
        stop_loss=stop,
        origin=Origin.strategy("orb", "0.1.0", signal_id=f"sig-{client_order_id}"),
    )


def close_intent(
    client_order_id: str = "c1", symbol: str = "CSBR", side: Side = Side.SELL, quantity: int = 48
) -> OrderIntent:
    return OrderIntent(
        client_order_id=client_order_id,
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


def allow(intent: OrderIntent) -> RiskDecision:
    return RiskDecision(
        intent.client_order_id, DECIDED_AT, Decision.ALLOW, intent.quantity, intent.quantity, ()
    )


def entry_assessment(intent: OrderIntent) -> RiskAssessment:
    sizing = SizingBreakdown(
        entry_price=Decimal("5.25"),
        per_share_risk=PER_SHARE,
        fixed_costs=FIXED,
        daily_headroom=Decimal("35"),
        budget=Decimal("15"),
        risk_quantity=intent.quantity,
        exposure_quantity=571,
        position_quantity=142,
        binding_cap=BindingCap.REQUEST,
    )
    return RiskAssessment(
        allow(intent), intent.quantity * PER_SHARE + FIXED, Decimal(0), False, sizing
    )


def close_assessment(intent: OrderIntent) -> RiskAssessment:
    return RiskAssessment(allow(intent), Decimal(0), Decimal(0), False, None)


def submitted(intent: OrderIntent) -> Order:
    return Order.submit(intent, allow(intent), SUBMITTED_AT)


def fill(
    fill_id: str,
    intent: OrderIntent,
    quantity: int,
    price: str,
    commission: str = "1.00",
    seconds: int = 1,
) -> Fill:
    return Fill(
        fill_id=fill_id,
        client_order_id=intent.client_order_id,
        symbol=intent.symbol,
        side=intent.side,
        quantity=quantity,
        price=Decimal(price),
        commission=Decimal(commission),
        filled_at=SUBMITTED_AT + timedelta(seconds=seconds),
    )


def open_entry(book: ExecutionLedger, intent: OrderIntent | None = None) -> OrderIntent:
    """Record and acknowledge an entry order."""
    intent = intent or entry_intent()
    book.record_submission(submitted(intent), entry_assessment(intent))
    book.record_status(intent.client_order_id, OrderStatus.ACCEPTED)
    return intent


def open_position(book: ExecutionLedger, quantity: int = 48, price: str = "5.25") -> OrderIntent:
    intent = open_entry(book, entry_intent(quantity=quantity))
    book.record_fill(fill("fe1", intent, quantity, price))
    return intent
