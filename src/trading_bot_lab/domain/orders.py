"""Order lifecycle: an immutable order whose status changes only through an explicit
transition table, and whose filled quantity changes only through fills (D5, D6)."""

from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Self

from trading_bot_lab.domain.trading import (
    InvalidTradingObjectError,
    OrderIntent,
    Origin,
    RiskDecision,
    Side,
    require_client_order_id,
    require_enum,
    require_positive_price,
    require_positive_quantity,
    require_symbol,
    require_utc,
)


class OrderStatus(StrEnum):
    SUBMIT_PENDING = "SUBMIT_PENDING"
    ACCEPTED = "ACCEPTED"
    UNKNOWN = "UNKNOWN"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"


_TRANSITIONS: dict[OrderStatus, frozenset[OrderStatus]] = {
    OrderStatus.SUBMIT_PENDING: frozenset(
        {OrderStatus.ACCEPTED, OrderStatus.REJECTED, OrderStatus.UNKNOWN}
    ),
    OrderStatus.UNKNOWN: frozenset(
        {OrderStatus.ACCEPTED, OrderStatus.REJECTED, OrderStatus.CANCELLED, OrderStatus.EXPIRED}
    ),
    OrderStatus.ACCEPTED: frozenset({OrderStatus.CANCELLED, OrderStatus.EXPIRED}),
    OrderStatus.PARTIALLY_FILLED: frozenset({OrderStatus.CANCELLED, OrderStatus.EXPIRED}),
}
"""Status changes other than fills. Statuses missing as keys are terminal."""

_FILLABLE = frozenset({OrderStatus.ACCEPTED, OrderStatus.PARTIALLY_FILLED, OrderStatus.UNKNOWN})
_TERMINAL = frozenset(
    {OrderStatus.FILLED, OrderStatus.CANCELLED, OrderStatus.REJECTED, OrderStatus.EXPIRED}
)


@dataclass(frozen=True, slots=True)
class Fill:
    """A confirmed execution. Its price may be sub-penny: no tick rule applies (D3)."""

    fill_id: str
    client_order_id: str
    symbol: str
    side: Side
    quantity: int
    price: Decimal
    commission: Decimal
    filled_at: datetime

    def __post_init__(self) -> None:
        if not self.fill_id:
            raise InvalidTradingObjectError("fill_id must not be empty")
        require_client_order_id(self.client_order_id)
        require_symbol(self.symbol)
        require_enum("side", self.side, Side)
        require_positive_quantity("quantity", self.quantity)
        require_positive_price("price", self.price)
        if not isinstance(self.commission, Decimal) or not self.commission.is_finite():
            raise InvalidTradingObjectError(
                f"commission must be a finite Decimal, got {self.commission!r}"
            )
        if self.commission < 0:
            raise InvalidTradingObjectError(
                f"commission must not be negative, got {self.commission}"
            )
        require_utc("filled_at", self.filled_at)

    @property
    def notional(self) -> Decimal:
        return self.price * self.quantity


@dataclass(frozen=True, slots=True)
class Order:
    """An authorised order. Every event returns a new Order; the original is unchanged."""

    intent: OrderIntent
    decision: RiskDecision
    status: OrderStatus
    submitted_at: datetime
    fills: tuple[Fill, ...] = ()

    def __post_init__(self) -> None:
        """Invariants hold for every construction path, not only `submit` and events."""
        intent, decision = self.intent, self.decision
        if not isinstance(intent, OrderIntent) or not isinstance(decision, RiskDecision):
            raise InvalidTradingObjectError("an order needs an OrderIntent and a RiskDecision")
        if not decision.is_allowed:
            raise InvalidTradingObjectError(
                f"cannot submit {intent.client_order_id}: the risk decision is REJECT"
            )
        if decision.client_order_id != intent.client_order_id:
            raise InvalidTradingObjectError(
                f"decision for client_order_id {decision.client_order_id} cannot authorise "
                f"{intent.client_order_id}"
            )
        if decision.requested_quantity != intent.quantity:
            raise InvalidTradingObjectError(
                f"decision requested {decision.requested_quantity} shares but the intent asks "
                f"for {intent.quantity}"
            )
        require_enum("status", self.status, OrderStatus)
        require_utc("submitted_at", self.submitted_at)
        if self.submitted_at < decision.decided_at:
            raise InvalidTradingObjectError("submitted_at must not be before decided_at")
        self._check_fills_match_status()

    def _check_fills_match_status(self) -> None:
        fill_ids = [fill.fill_id for fill in self.fills]
        if len(set(fill_ids)) != len(fill_ids):
            raise InvalidTradingObjectError(f"duplicate fill ids in {fill_ids}")
        for fill in self.fills:
            if not isinstance(fill, Fill):
                raise InvalidTradingObjectError(f"fills must be Fill objects, got {fill!r}")
            self._check_fill_belongs(fill)
        filled = sum(fill.quantity for fill in self.fills)
        if filled > self.quantity:
            raise InvalidTradingObjectError(
                f"filled {filled} exceeds the remaining quantity of an order of {self.quantity}"
            )
        consistent = {
            OrderStatus.FILLED: filled == self.quantity,
            OrderStatus.PARTIALLY_FILLED: 0 < filled < self.quantity,
            OrderStatus.CANCELLED: filled < self.quantity,
            OrderStatus.EXPIRED: filled < self.quantity,
        }.get(self.status, filled == 0)
        if not consistent:
            raise InvalidTradingObjectError(
                f"status {self.status} is inconsistent with {filled} of {self.quantity} filled"
            )

    def _check_fill_belongs(self, fill: Fill) -> None:
        intent = self.intent
        if (fill.client_order_id, fill.symbol, fill.side) != (
            intent.client_order_id,
            intent.symbol,
            intent.side,
        ):
            raise InvalidTradingObjectError(
                f"fill {fill.fill_id} ({fill.client_order_id} {fill.symbol} {fill.side}) does not "
                f"match order {intent.client_order_id} {intent.symbol} {intent.side}"
            )
        if fill.filled_at < self.submitted_at:
            raise InvalidTradingObjectError(
                f"fill {fill.fill_id} is before the order was submitted"
            )

    @classmethod
    def submit(cls, intent: OrderIntent, decision: RiskDecision, submitted_at: datetime) -> Self:
        """A new order in SUBMIT_PENDING. Any construction path enforces the ALLOW rule."""
        return cls(
            intent=intent,
            decision=decision,
            status=OrderStatus.SUBMIT_PENDING,
            submitted_at=submitted_at,
        )

    @property
    def quantity(self) -> int:
        """The authorised quantity, which may be less than the intent asked for."""
        return self.decision.authorised_quantity

    @property
    def client_order_id(self) -> str:
        return self.intent.client_order_id

    @property
    def origin(self) -> Origin:
        return self.intent.origin

    @property
    def is_terminal(self) -> bool:
        return self.status in _TERMINAL

    @property
    def filled_quantity(self) -> int:
        return sum(fill.quantity for fill in self.fills)

    @property
    def remaining_quantity(self) -> int:
        return self.quantity - self.filled_quantity

    @property
    def filled_notional(self) -> Decimal:
        return sum((fill.notional for fill in self.fills), Decimal(0))

    @property
    def total_commission(self) -> Decimal:
        return sum((fill.commission for fill in self.fills), Decimal(0))

    @property
    def average_fill_price(self) -> Decimal | None:
        """Notional / quantity; exact when the division terminates. Not for accounting."""
        filled = self.filled_quantity
        return self.filled_notional / filled if filled else None

    def transition_to(self, target: OrderStatus) -> Self:
        """A status change that is not a fill (acknowledgement, cancel, expiry, ...)."""
        require_enum("target", target, OrderStatus)
        if target not in _TRANSITIONS.get(self.status, frozenset()):
            raise InvalidTradingObjectError(
                f"order {self.client_order_id} cannot move from {self.status} to {target}"
            )
        return replace(self, status=target)

    def apply_fill(self, fill: Fill) -> Self:
        if self.status not in _FILLABLE:
            raise InvalidTradingObjectError(
                f"order {self.client_order_id} in status {self.status} cannot receive fills"
            )
        self._check_fill_belongs(fill)
        if any(applied.fill_id == fill.fill_id for applied in self.fills):
            raise InvalidTradingObjectError(f"fill {fill.fill_id} was already applied")
        if fill.quantity > self.remaining_quantity:
            raise InvalidTradingObjectError(
                f"fill {fill.fill_id} of {fill.quantity} exceeds the remaining quantity "
                f"{self.remaining_quantity}"
            )
        fills = (*self.fills, fill)
        filled = sum(applied.quantity for applied in fills)
        status = OrderStatus.FILLED if filled == self.quantity else OrderStatus.PARTIALLY_FILLED
        return replace(self, fills=fills, status=status)
