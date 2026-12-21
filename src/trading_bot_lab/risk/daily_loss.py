"""Daily loss guard (D4, approved by the user on 2026-12-21).

- day_loss: what was really lost (realized net + unrealized losses at the conservative mark,
  with estimated exit costs). It alone drives the latch.
- committed_loss: what could be lost if every stop is hit (realized net + each position's
  worst case + pending reserves). It limits the headroom for new entries.
An open position's unrealized loss is part of its worst case, never added to it.
"""

from decimal import Decimal

from trading_bot_lab.domain.trading import Direction
from trading_bot_lab.risk.costs import CostEstimate
from trading_bot_lab.risk.limits import RiskLimits
from trading_bot_lab.risk.snapshot import OpenPosition, RiskSnapshot

ZERO = Decimal(0)


def day_loss(snapshot: RiskSnapshot, costs: CostEstimate | None) -> Decimal:
    unrealized = sum(
        (
            max(
                ZERO,
                _adverse_move(position, position.mark) * position.quantity
                + exit_costs(position, position.mark, costs),
            )
            for position in snapshot.open_positions
        ),
        ZERO,
    )
    return -snapshot.realized_net_today + unrealized


def committed_loss(snapshot: RiskSnapshot, costs: CostEstimate | None) -> Decimal:
    open_worst = sum(
        (
            max(
                ZERO,
                _adverse_move(position, _worst_price(position)) * position.quantity
                + exit_costs(position, _worst_price(position), costs),
            )
            for position in snapshot.open_positions
        ),
        ZERO,
    )
    reserved = sum((entry.reserved_risk for entry in snapshot.pending_entries), ZERO)
    return -snapshot.realized_net_today + open_worst + reserved


def headroom(snapshot: RiskSnapshot, costs: CostEstimate | None, limits: RiskLimits) -> Decimal:
    return limits.daily_loss_limit - committed_loss(snapshot, costs)


def should_latch(snapshot: RiskSnapshot, costs: CostEstimate | None, limits: RiskLimits) -> bool:
    return day_loss(snapshot, costs) >= limits.daily_loss_limit


def exit_costs(position: OpenPosition, price: Decimal, costs: CostEstimate | None) -> Decimal:
    """Slippage at `price`, one commission and, when the exit is a sell, the sell fee.
    Zero when costs are unknown: entries are rejected for that reason anyway."""
    if costs is None:
        return ZERO
    quantity = position.quantity
    total = costs.slippage(price) * quantity + costs.commission(quantity)
    if position.direction is Direction.LONG:
        total += costs.regulatory_fee_per_share_sold * quantity
    return total


def _adverse_move(position: OpenPosition, price: Decimal) -> Decimal:
    """Per-share loss if the position were exited at `price` (negative when in profit)."""
    if position.direction is Direction.LONG:
        return position.average_entry - price
    return price - position.average_entry


def _worst_price(position: OpenPosition) -> Decimal:
    """Exit price if the stop is hit, or the mark if price already gapped through it."""
    if position.direction is Direction.LONG:
        return min(position.stop, position.mark)
    return max(position.stop, position.mark)
