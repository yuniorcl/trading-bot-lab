"""Risk policy: sizes or rejects one intent from explicit inputs and explains every number.

Pure and deterministic (D1): no clock, store or broker. Formulas in the change design:
sizing D3, daily loss D4, gates D5, closes D6, short availability D7, exact arithmetic D8.
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from trading_bot_lab.config.models import ShortAssumptions
from trading_bot_lab.domain.trading import (
    Decision,
    Direction,
    OrderIntent,
    Purpose,
    RiskDecision,
    Side,
)
from trading_bot_lab.risk.costs import CostEstimate
from trading_bot_lab.risk.daily_loss import committed_loss, day_loss
from trading_bot_lab.risk.limits import RiskLimits
from trading_bot_lab.risk.snapshot import RiskSnapshot

ZERO = Decimal(0)


class ShortAvailability(StrEnum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    UNKNOWN = "UNKNOWN"


def short_availability(short: ShortAssumptions) -> ShortAvailability:
    """AVAILABLE only under the explicit, exploratory assumption of unlimited locates (D6)."""
    return (
        ShortAvailability.AVAILABLE if short.assume_unlimited_locates else ShortAvailability.UNKNOWN
    )


class BindingCap(StrEnum):
    """Which limit decided the authorised quantity."""

    REQUEST = "REQUEST"
    RISK_BUDGET = "RISK_BUDGET"
    GROSS_EXPOSURE = "GROSS_EXPOSURE"
    POSITION_SIZE = "POSITION_SIZE"


@dataclass(frozen=True, slots=True)
class SizingBreakdown:
    entry_price: Decimal
    per_share_risk: Decimal
    fixed_costs: Decimal
    daily_headroom: Decimal
    budget: Decimal
    risk_quantity: int
    exposure_quantity: int
    position_quantity: int
    binding_cap: BindingCap


@dataclass(frozen=True, slots=True)
class RiskAssessment:
    decision: RiskDecision
    reserved_risk: Decimal
    day_loss: Decimal
    should_latch: bool
    sizing: SizingBreakdown | None


class RiskPolicy:
    def __init__(self, limits: RiskLimits) -> None:
        self._limits = limits

    def evaluate(
        self,
        intent: OrderIntent,
        snapshot: RiskSnapshot,
        *,
        costs: CostEstimate | None,
        reference_price: Decimal | None,
        short_availability: ShortAvailability,
        decided_at: datetime,
    ) -> RiskAssessment:
        loss = day_loss(snapshot, costs)
        latch = loss >= self._limits.daily_loss_limit
        if intent.purpose is Purpose.CLOSE:
            reasons = _close_reasons(intent, snapshot)
            return _assessment(
                intent, decided_at, reasons, intent.quantity, ZERO, loss, latch, None
            )

        entry_price = _entry_price(intent, reference_price)
        reasons = self._entry_gate_reasons(
            intent, snapshot, costs, entry_price, reference_price, short_availability, latch
        )
        if reasons or costs is None or entry_price is None:
            return _assessment(intent, decided_at, reasons, 0, ZERO, loss, latch, None)

        sizing = self._size(intent, snapshot, costs, entry_price)
        quantity = min(
            intent.quantity,
            sizing.risk_quantity,
            sizing.exposure_quantity,
            sizing.position_quantity,
        )
        if quantity < 1:
            reasons = [_EMPTY_SIZE_REASON[sizing.binding_cap]]
            return _assessment(intent, decided_at, reasons, 0, ZERO, loss, latch, sizing)
        reserved = sizing.per_share_risk * quantity + sizing.fixed_costs
        return _assessment(intent, decided_at, [], quantity, reserved, loss, latch, sizing)

    def _entry_gate_reasons(
        self,
        intent: OrderIntent,
        snapshot: RiskSnapshot,
        costs: CostEstimate | None,
        entry_price: Decimal | None,
        reference_price: Decimal | None,
        short_availability: ShortAvailability,
        latch: bool,
    ) -> list[str]:
        limits = self._limits
        reasons: list[str] = []
        if snapshot.daily_loss_latched:
            reasons.append("daily loss limit is latched until the next session")
        elif latch:
            reasons.append(f"daily loss limit reached ({limits.daily_loss_limit})")
        if snapshot.unknown_order_state:
            reasons.append("order state is unknown")
        if snapshot.data_stale:
            reasons.append("data is stale")
        if costs is None:
            reasons.append("costs are unknown")
        if entry_price is None:
            reasons.append(
                f"MARKET entry needs a positive reference price with the stop on its protective "
                f"side (reference price {reference_price}, stop {intent.stop_loss})"
            )
        elif entry_price > limits.max_symbol_price:
            reasons.append(
                f"entry price {entry_price} is above the maximum symbol price "
                f"{limits.max_symbol_price}"
            )
        in_use = snapshot.symbols_in_use
        if intent.symbol in in_use:
            reasons.append(
                f"{intent.symbol} already has a position or pending entry "
                "(no adding, averaging down or reversal)"
            )
        elif len(in_use) >= limits.max_concurrent_symbols:
            reasons.append(
                f"max concurrent symbols reached ({limits.max_concurrent_symbols}: "
                f"{', '.join(sorted(in_use))})"
            )
        if intent.direction is Direction.SHORT:
            if short_availability is not ShortAvailability.AVAILABLE:
                reasons.append(f"short availability is {short_availability}")
            if costs is not None and costs.locate_cost_bps is None:
                reasons.append("locate cost is unknown")
        return reasons

    def _size(
        self, intent: OrderIntent, snapshot: RiskSnapshot, costs: CostEstimate, entry_price: Decimal
    ) -> SizingBreakdown:
        limits = self._limits
        stop = intent.stop_loss
        if stop is None:  # guaranteed by OrderIntent for OPEN; kept for the type checker
            raise ValueError("an OPEN intent has a stop_loss")
        per_share = (
            abs(entry_price - stop)
            + costs.slippage(entry_price)
            + costs.slippage(stop)
            + 2 * costs.commission_per_share
            + costs.regulatory_fee_per_share_sold
        )
        if intent.direction is Direction.SHORT:
            per_share += costs.locate(entry_price)
        fixed = 2 * costs.min_commission_per_order
        room = limits.daily_loss_limit - committed_loss(snapshot, costs)
        budget = min(limits.max_risk_per_trade, room)
        exposure = sum((row.quantity * row.mark for row in snapshot.open_positions), ZERO) + sum(
            (row.quantity * row.entry_price for row in snapshot.pending_entries), ZERO
        )
        exposure_room = snapshot.equity * limits.max_gross_exposure_equity_multiple - exposure
        risk_quantity = _whole_shares(budget - fixed, per_share)
        exposure_quantity = _whole_shares(exposure_room, entry_price)
        position_quantity = _whole_shares(
            snapshot.equity * limits.max_position_equity_fraction, entry_price
        )
        caps = (
            (risk_quantity, BindingCap.RISK_BUDGET),
            (exposure_quantity, BindingCap.GROSS_EXPOSURE),
            (position_quantity, BindingCap.POSITION_SIZE),
        )
        smallest, cap = min(caps, key=lambda pair: pair[0])
        binding = BindingCap.REQUEST if intent.quantity <= smallest else cap
        return SizingBreakdown(
            entry_price=entry_price,
            per_share_risk=per_share,
            fixed_costs=fixed,
            daily_headroom=room,
            budget=budget,
            risk_quantity=risk_quantity,
            exposure_quantity=exposure_quantity,
            position_quantity=position_quantity,
            binding_cap=binding,
        )


_EMPTY_SIZE_REASON = {
    BindingCap.RISK_BUDGET: "risk budget (after fixed costs and daily headroom) covers no share",
    BindingCap.GROSS_EXPOSURE: "gross exposure limit leaves room for no share",
    BindingCap.POSITION_SIZE: "position size limit allows no share",
    BindingCap.REQUEST: "requested quantity is zero",
}


def _entry_price(intent: OrderIntent, reference_price: Decimal | None) -> Decimal | None:
    """Limit, else stop, else a valid reference price with the stop on its protective side."""
    if intent.entry_price is not None:
        return intent.entry_price
    if (
        not isinstance(reference_price, Decimal)
        or not reference_price.is_finite()
        or reference_price <= 0
        or intent.stop_loss is None
    ):
        return None
    protective = (
        intent.stop_loss < reference_price
        if intent.side is Side.BUY
        else intent.stop_loss > reference_price
    )
    return reference_price if protective else None


def _close_reasons(intent: OrderIntent, snapshot: RiskSnapshot) -> list[str]:
    """Closes only reduce, and stay allowed while blocked (D6)."""
    position = snapshot.position(intent.symbol)
    if position is None or position.direction is not intent.direction:
        return [f"no open {intent.direction} position in {intent.symbol} to close"]
    available = position.quantity - snapshot.pending_close_quantity(intent.symbol)
    if intent.quantity > available:
        return [
            f"close of {intent.quantity} exceeds the {available} shares left to close "
            "(would be a reversal)"
        ]
    return []


def _whole_shares(amount: Decimal, per_share: Decimal) -> int:
    """Exact floor of amount / per_share for positive values; 0 otherwise (D8)."""
    if amount <= 0 or per_share <= 0:
        return 0
    return int(amount // per_share)


def _assessment(
    intent: OrderIntent,
    decided_at: datetime,
    reasons: list[str],
    quantity: int,
    reserved: Decimal,
    loss: Decimal,
    latch: bool,
    sizing: SizingBreakdown | None,
) -> RiskAssessment:
    allowed = not reasons
    decision = RiskDecision(
        client_order_id=intent.client_order_id,
        decided_at=decided_at,
        decision=Decision.ALLOW if allowed else Decision.REJECT,
        requested_quantity=intent.quantity,
        authorised_quantity=quantity if allowed else 0,
        reasons=tuple(reasons),
    )
    return RiskAssessment(
        decision=decision,
        reserved_risk=reserved if allowed else ZERO,
        day_loss=loss,
        should_latch=latch,
        sizing=sizing,
    )
