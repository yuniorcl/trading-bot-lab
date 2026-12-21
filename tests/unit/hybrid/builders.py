"""Builders for hybrid exit rule tests. Base case: long 100 at 5.00, stop 4.80, R = 0.20."""

from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from trading_bot_lab.domain.trading import Direction
from trading_bot_lab.hybrid.plan import BreakevenMode, ExitPlan, Target
from trading_bot_lab.hybrid.rule import ExitTag, Observation

START = datetime(2026, 12, 18, 14, 45, tzinfo=UTC)
EXIT_BY = datetime(2026, 12, 18, 20, 45, tzinfo=UTC)
HALF_AND_HALF = (Target(Decimal(1), Decimal("0.5")), Target(Decimal(2), Decimal("0.5")))


def plan(
    direction: Direction = Direction.LONG,
    stop: str | None = None,
    targets: tuple[Target, ...] = HALF_AND_HALF,
    breakeven: BreakevenMode = BreakevenMode.NONE,
    max_quantity: int = 200,
) -> ExitPlan:
    default_stop = "4.80" if direction is Direction.LONG else "5.20"
    return ExitPlan(
        plan_id="plan-1",
        version="0.1.0",
        symbol="CSBR",
        direction=direction,
        stop=Decimal(stop or default_stop),
        targets=targets,
        max_quantity=max_quantity,
        exit_by=EXIT_BY,
        breakeven=breakeven,
    )


def observe(
    mark: str,
    *,
    entry_filled: int = 100,
    entry_done: bool = True,
    exit_fills: Mapping[ExitTag, int] | None = None,
    position_quantity: int | None = None,
    average_entry: str = "5.00",
    direction: Direction = Direction.LONG,
    minutes: int = 1,
) -> Observation:
    fills = dict(exit_fills or {})
    quantity = (
        entry_filled - sum(fills.values()) if position_quantity is None else position_quantity
    )
    return Observation(
        at=START + timedelta(minutes=minutes),
        symbol="CSBR",
        mark=Decimal(mark),
        position_direction=direction if quantity else None,
        position_quantity=quantity,
        average_entry=Decimal(average_entry) if quantity else None,
        entry_filled=entry_filled,
        entry_done=entry_done,
        exit_fills=fills,
    )


def at_exit_by(observation: Observation) -> Observation:
    return replace(observation, at=EXIT_BY)
