from datetime import datetime
from decimal import Decimal

import pytest

from trading_bot_lab.domain.trading import Direction
from trading_bot_lab.hybrid.plan import BreakevenMode, ExitPlan, InvalidExitPlanError, Target

from .builders import EXIT_BY, HALF_AND_HALF, plan


def test_should_accept_the_research_example_plan() -> None:
    accepted = plan(breakeven=BreakevenMode.ENTRY_PRICE)

    assert accepted.targets == HALF_AND_HALF
    assert accepted.direction is Direction.LONG


def test_should_accept_targets_below_one_hundred_percent() -> None:
    assert plan(targets=(Target(Decimal(1), Decimal("0.3")),)).targets[0].fraction == Decimal("0.3")


@pytest.mark.parametrize(
    "targets",
    [
        (Target(Decimal(1), Decimal("0.6")), Target(Decimal(2), Decimal("0.5"))),
        (Target(Decimal(2), Decimal("0.5")), Target(Decimal(1), Decimal("0.5"))),
        (Target(Decimal(1), Decimal("0.5")), Target(Decimal(1), Decimal("0.5"))),
        (),
        tuple(Target(Decimal(k), Decimal("0.1")) for k in range(1, 7)),
    ],
    ids=["over-100", "unordered", "repeated", "none", "too-many"],
)
def test_should_refuse_invalid_targets(targets: tuple[Target, ...]) -> None:
    with pytest.raises(InvalidExitPlanError):
        plan(targets=targets)


@pytest.mark.parametrize(
    ("r_multiple", "fraction"),
    [
        (Decimal(0), Decimal("0.5")),
        (Decimal(-1), Decimal("0.5")),
        (Decimal(1), Decimal(0)),
        (Decimal(1), Decimal("1.1")),
        (1, Decimal("0.5")),
        (Decimal(1), 0.5),
        (Decimal("NaN"), Decimal("0.5")),
    ],
    ids=[
        "zero-r",
        "negative-r",
        "zero-fraction",
        "fraction-over-one",
        "int-r",
        "float-fraction",
        "nan",
    ],
)
def test_should_refuse_an_invalid_target(r_multiple: object, fraction: object) -> None:
    with pytest.raises(InvalidExitPlanError):
        Target(r_multiple, fraction)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "overrides",
    [
        {"stop": Decimal("4.805")},
        {"stop": Decimal(0)},
        {"max_quantity": 0},
        {"max_quantity": True},
        {"exit_by": datetime(2026, 12, 18, 15, 45)},
        {"plan_id": "bad id"},
        {"version": ""},
        {"symbol": "csbr"},
        {"direction": "LONG"},
        {"breakeven": "ENTRY_PRICE"},
    ],
    ids=lambda overrides: next(iter(overrides)),
)
def test_should_refuse_an_invalid_plan_field(overrides: dict[str, object]) -> None:
    fields: dict[str, object] = {
        "plan_id": "plan-1",
        "version": "0.1.0",
        "symbol": "CSBR",
        "direction": Direction.LONG,
        "stop": Decimal("4.80"),
        "targets": HALF_AND_HALF,
        "max_quantity": 200,
        "exit_by": EXIT_BY,
        "breakeven": BreakevenMode.NONE,
    } | overrides

    with pytest.raises(InvalidExitPlanError):
        ExitPlan(**fields)  # type: ignore[arg-type]


def test_should_refuse_targets_given_as_a_list() -> None:
    with pytest.raises(InvalidExitPlanError):
        plan(targets=list(HALF_AND_HALF))  # type: ignore[arg-type]
