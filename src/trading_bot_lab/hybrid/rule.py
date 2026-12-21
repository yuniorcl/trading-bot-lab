"""The hybrid exit rule: a pure step that returns the exit orders that should be working.

Invariant (D2): stop quantity + every exit quantity <= observed position, so even if every
desired order fills at once the position cannot be oversold or reversed.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from enum import StrEnum
from typing import Self

from trading_bot_lab.domain.trading import (
    ONE_DOLLAR,
    PENNY,
    SUB_PENNY,
    Direction,
    InvalidTradingObjectError,
    require_utc,
)
from trading_bot_lab.hybrid.plan import BreakevenMode, ExitPlan

ZERO = Decimal(0)


class HybridRuleError(ValueError):
    """An observation or command is invalid; the rule cannot decide from it."""


class PlanStatus(StrEnum):
    ARMED = "ARMED"
    ACTIVE = "ACTIVE"
    EXITING = "EXITING"
    SUSPENDED = "SUSPENDED"
    DONE = "DONE"
    HANDED_OFF = "HANDED_OFF"


TERMINAL = frozenset({PlanStatus.DONE, PlanStatus.HANDED_OFF})


class ExitTag(StrEnum):
    STOP = "STOP"
    TARGET_1 = "TARGET_1"
    TARGET_2 = "TARGET_2"
    TARGET_3 = "TARGET_3"
    TARGET_4 = "TARGET_4"
    TARGET_5 = "TARGET_5"
    STOP_BREACH = "STOP_BREACH"
    TIME = "TIME"

    @classmethod
    def target(cls, index: int) -> "ExitTag":
        return cls(f"TARGET_{index + 1}")


@dataclass(frozen=True, slots=True)
class StopExit:
    quantity: int
    stop_price: Decimal


@dataclass(frozen=True, slots=True)
class ExitOrder:
    """A desired exit; `limit_price` None means a market order."""

    tag: ExitTag
    quantity: int
    limit_price: Decimal | None


@dataclass(frozen=True, slots=True)
class ExitDecision:
    status: PlanStatus
    stop: StopExit | None
    exits: tuple[ExitOrder, ...]
    reasons: tuple[str, ...] = ()

    @classmethod
    def empty(cls, status: PlanStatus, reasons: tuple[str, ...] = ()) -> Self:
        return cls(status, None, (), reasons)


@dataclass(frozen=True, slots=True)
class Observation:
    at: datetime
    symbol: str
    mark: Decimal
    position_direction: Direction | None
    position_quantity: int
    average_entry: Decimal | None
    entry_filled: int
    entry_done: bool
    exit_fills: Mapping[ExitTag, int] = field(default_factory=dict)

    def filled(self, tag: ExitTag) -> int:
        return self.exit_fills.get(tag, 0)

    @property
    def total_exit_fills(self) -> int:
        return sum(self.exit_fills.values())


@dataclass(frozen=True, slots=True)
class HybridProgress:
    status: PlanStatus
    stop: Decimal
    entry_price: Decimal | None = None
    targets_triggered: int = 0
    breach_quantity: int = 0
    breached_through: int = 0
    suspension_reasons: tuple[str, ...] = ()

    @classmethod
    def start(cls, plan: ExitPlan) -> Self:
        return cls(PlanStatus.ARMED, plan.stop)


def handoff(progress: HybridProgress) -> HybridProgress:
    """The user takes the position back; the rule wants no orders from now on."""
    if progress.status is PlanStatus.DONE:
        raise HybridRuleError("a finished plan cannot be handed off")
    return replace(progress, status=PlanStatus.HANDED_OFF)


def step(
    plan: ExitPlan, progress: HybridProgress, observation: Observation
) -> tuple[HybridProgress, ExitDecision]:
    """Pure and deterministic: same inputs, same outputs (D1)."""
    if progress.status in TERMINAL:
        return progress, ExitDecision.empty(progress.status)
    _validate(plan, observation)
    if progress.status is PlanStatus.SUSPENDED:
        return progress, _suspended(plan, progress, observation, progress.suspension_reasons)

    divergence = _divergence(plan, progress, observation)
    if divergence:
        suspended = replace(progress, status=PlanStatus.SUSPENDED, suspension_reasons=divergence)
        return suspended, _suspended(plan, suspended, observation, divergence)

    position = observation.position_quantity
    if observation.entry_filled == 0:
        return replace(progress, status=PlanStatus.ARMED), ExitDecision.empty(PlanStatus.ARMED)
    if position == 0 and observation.entry_done:
        return replace(progress, status=PlanStatus.DONE), ExitDecision.empty(PlanStatus.DONE)
    if observation.at >= plan.exit_by:
        exits = (ExitOrder(ExitTag.TIME, position, None),) if position else ()
        return replace(progress, status=PlanStatus.EXITING), ExitDecision(
            PlanStatus.EXITING, None, exits, ("exit_by reached",)
        )
    if not observation.entry_done:
        active = replace(progress, status=PlanStatus.ACTIVE)
        return active, ExitDecision(
            PlanStatus.ACTIVE,
            _stop(position, active.stop),
            (),
            ("entry order still working: targets wait for it to end",),
        )
    return _manage(plan, progress, observation)


def _manage(
    plan: ExitPlan, progress: HybridProgress, observation: Observation
) -> tuple[HybridProgress, ExitDecision]:
    entry = progress.entry_price
    if entry is None:
        entry = observation.average_entry
        if entry is None:  # position > 0 is guaranteed here; kept for the type checker
            raise HybridRuleError("an open position needs an average entry")
    long = plan.direction is Direction.LONG
    risk = abs(entry - plan.stop)
    quantities = _target_quantities(plan, observation.entry_filled)
    prices = [
        _round(
            entry + target.r_multiple * risk if long else entry - target.r_multiple * risk,
            down=long,
        )
        for target in plan.targets
    ]

    triggered = progress.targets_triggered
    while triggered < len(plan.targets) and _reached(long, observation.mark, prices[triggered]):
        triggered += 1

    unfilled = [
        max(0, quantities[i] - observation.filled(ExitTag.target(i))) for i in range(triggered)
    ]
    breach_quantity = progress.breach_quantity
    breached_through = progress.breached_through
    pending = sum(unfilled[breached_through:])
    if pending and _breached(long, observation.mark, progress.stop):
        breach_quantity += pending
        breached_through = triggered

    stop = progress.stop
    first = next((i for i, quantity in enumerate(quantities) if quantity), None)
    if (
        plan.breakeven is BreakevenMode.ENTRY_PRICE
        and first is not None
        and observation.filled(ExitTag.target(first)) >= quantities[first]
    ):
        breakeven = _round(entry, down=not long)
        stop = max(stop, breakeven) if long else min(stop, breakeven)

    # Allocate the position: breach first, then triggered targets in order, the rest to the stop.
    room = observation.position_quantity
    exits: list[ExitOrder] = []
    breach_left = min(room, max(0, breach_quantity - observation.filled(ExitTag.STOP_BREACH)))
    if breach_left:
        exits.append(ExitOrder(ExitTag.STOP_BREACH, breach_left, None))
        room -= breach_left
    for i in range(breached_through, triggered):
        quantity = min(room, unfilled[i])
        if quantity:
            exits.append(ExitOrder(ExitTag.target(i), quantity, prices[i]))
            room -= quantity

    new_progress = replace(
        progress,
        status=PlanStatus.ACTIVE,
        stop=stop,
        entry_price=entry,
        targets_triggered=triggered,
        breach_quantity=breach_quantity,
        breached_through=breached_through,
    )
    return new_progress, ExitDecision(PlanStatus.ACTIVE, _stop(room, stop), tuple(exits))


def _divergence(
    plan: ExitPlan, progress: HybridProgress, observation: Observation
) -> tuple[str, ...]:
    reasons: list[str] = []
    expected = observation.entry_filled - observation.total_exit_fills
    if observation.position_quantity != expected:
        reasons.append(
            f"observed position {observation.position_quantity} differs from the "
            f"{expected} the plan's fills explain"
        )
    if observation.position_quantity and observation.position_direction is not plan.direction:
        reasons.append(
            f"observed direction {observation.position_direction} is not {plan.direction}"
        )
    if observation.entry_filled > plan.max_quantity:
        reasons.append(
            f"entry filled {observation.entry_filled} exceeds max_quantity {plan.max_quantity}"
        )
    entry = progress.entry_price or observation.average_entry
    if entry is not None:
        protective = plan.stop < entry if plan.direction is Direction.LONG else plan.stop > entry
        if not protective:
            reasons.append(f"stop {plan.stop} is not on the protective side of entry {entry}")
    return tuple(reasons)


def _suspended(
    plan: ExitPlan, progress: HybridProgress, observation: Observation, reasons: tuple[str, ...]
) -> ExitDecision:
    """Keep only the protective stop, capped at the observed quantity (D7)."""
    same_side = observation.position_direction is plan.direction
    quantity = observation.position_quantity if same_side else 0
    return ExitDecision(PlanStatus.SUSPENDED, _stop(quantity, progress.stop), (), reasons)


def _target_quantities(plan: ExitPlan, entry_filled: int) -> list[int]:
    quantities = [int(entry_filled * target.fraction) for target in plan.targets]
    if plan.fully_targeted:
        quantities[-1] = entry_filled - sum(quantities[:-1])
    return quantities


def _stop(quantity: int, price: Decimal) -> StopExit | None:
    return StopExit(quantity, price) if quantity > 0 else None


def _reached(long: bool, mark: Decimal, price: Decimal) -> bool:
    return mark >= price if long else mark <= price


def _breached(long: bool, mark: Decimal, stop: Decimal) -> bool:
    return mark <= stop if long else mark >= stop


def _round(price: Decimal, *, down: bool) -> Decimal:
    """Round to the US minimum increment ($0.01 from $1, $0.0001 below)."""
    increment = PENNY if price >= ONE_DOLLAR else SUB_PENNY
    return price.quantize(increment, rounding=ROUND_FLOOR if down else ROUND_CEILING)


def _validate(plan: ExitPlan, observation: Observation) -> None:
    try:
        require_utc("at", observation.at)
    except InvalidTradingObjectError as error:
        raise HybridRuleError(str(error)) from error
    if observation.symbol != plan.symbol:
        raise HybridRuleError(
            f"observation for {observation.symbol} given to the plan for {plan.symbol}"
        )
    mark = observation.mark
    if not isinstance(mark, Decimal) or not mark.is_finite() or mark <= 0:
        raise HybridRuleError(f"mark must be a positive finite Decimal, got {mark!r}")
    for name in ("position_quantity", "entry_filled"):
        value = getattr(observation, name)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise HybridRuleError(f"{name} must be a non-negative int, got {value!r}")
    for tag, quantity in observation.exit_fills.items():
        if not isinstance(tag, ExitTag):
            raise HybridRuleError(f"exit fill keys must be ExitTag, got {tag!r}")
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 0:
            raise HybridRuleError(
                f"exit fill for {tag} must be a non-negative int, got {quantity!r}"
            )
    open_position = observation.position_quantity > 0
    if (observation.position_direction is not None) != open_position:
        raise HybridRuleError("position_direction is required exactly when a position is open")
    if (observation.average_entry is not None) != open_position:
        raise HybridRuleError("average_entry is required exactly when a position is open")
