import random
from dataclasses import replace
from datetime import datetime
from decimal import Decimal

import pytest

from trading_bot_lab.domain.trading import Direction
from trading_bot_lab.hybrid.plan import BreakevenMode, ExitPlan, Target
from trading_bot_lab.hybrid.rule import (
    ExitDecision,
    ExitOrder,
    ExitTag,
    HybridProgress,
    HybridRuleError,
    PlanStatus,
    StopExit,
    handoff,
    step,
)

from .builders import at_exit_by, observe, plan


def _run(exit_plan: ExitPlan, *observations: object) -> tuple[HybridProgress, ExitDecision]:
    progress = HybridProgress.start(exit_plan)
    decision = ExitDecision.empty(progress.status)
    for observation in observations:
        progress, decision = step(exit_plan, progress, observation)  # type: ignore[arg-type]
    return progress, decision


def _limit(tag: ExitTag, quantity: int, price: str) -> ExitOrder:
    return ExitOrder(tag, quantity, Decimal(price))


def _market(tag: ExitTag, quantity: int) -> ExitOrder:
    return ExitOrder(tag, quantity, None)


# --- Before and during the entry ------------------------------------------------------------


def test_should_want_no_orders_when_armed_without_fills() -> None:
    progress, decision = _run(plan(), observe("5.00", entry_filled=0, entry_done=False))

    assert progress.status is PlanStatus.ARMED
    assert (decision.stop, decision.exits) == (None, ())


def test_should_protect_the_filled_entry_with_the_stop() -> None:
    progress, decision = _run(plan(), observe("5.05"))

    assert progress.status is PlanStatus.ACTIVE
    assert decision.stop == StopExit(100, Decimal("4.80"))
    assert decision.exits == ()


def test_should_not_trigger_targets_while_the_entry_is_still_working() -> None:
    progress, decision = _run(plan(), observe("5.30", entry_filled=40, entry_done=False))

    assert decision.stop == StopExit(40, Decimal("4.80"))
    assert decision.exits == ()
    assert progress.targets_triggered == 0
    assert any("entry" in reason for reason in decision.reasons)


# --- Targets as simulated OCO -----------------------------------------------------------------


def test_should_trigger_the_first_target_and_shrink_the_stop() -> None:
    progress, decision = _run(plan(), observe("5.21"))

    assert decision.stop == StopExit(50, Decimal("4.80"))
    assert decision.exits == (_limit(ExitTag.TARGET_1, 50, "5.20"),)
    assert progress.targets_triggered == 1


def test_should_trigger_several_targets_on_a_gap() -> None:
    _, decision = _run(plan(), observe("5.45"))

    assert decision.stop is None
    assert decision.exits == (
        _limit(ExitTag.TARGET_1, 50, "5.20"),
        _limit(ExitTag.TARGET_2, 50, "5.40"),
    )


def test_should_keep_a_triggered_target_until_it_fills_even_if_price_retreats() -> None:
    exit_plan = plan()
    _, decision = _run(exit_plan, observe("5.21"), observe("5.10", minutes=2))

    assert decision.exits == (_limit(ExitTag.TARGET_1, 50, "5.20"),)
    assert decision.stop == StopExit(50, Decimal("4.80"))


def test_should_follow_partial_target_fills() -> None:
    _, decision = _run(plan(), observe("5.21"), observe("5.22", exit_fills={ExitTag.TARGET_1: 20}))

    assert decision.exits == (_limit(ExitTag.TARGET_1, 30, "5.20"),)
    assert decision.stop == StopExit(50, Decimal("4.80"))


def test_should_round_target_prices_toward_the_entry() -> None:
    _, decision = _run(plan(), observe("5.21", average_entry="5.003"))

    assert decision.exits[0].limit_price == Decimal("5.20")  # 5.003 + 0.203 = 5.206


def test_should_round_short_target_prices_toward_the_entry() -> None:
    short = plan(direction=Direction.SHORT, stop="5.20")

    _, decision = _run(short, observe("4.75", average_entry="4.997", direction=Direction.SHORT))

    assert decision.exits[0].limit_price == Decimal("4.80")  # 4.997 - 0.203 = 4.794


def test_should_give_the_rounding_rest_to_the_last_target() -> None:
    _, decision = _run(plan(), observe("5.45", entry_filled=99))

    assert [exit_order.quantity for exit_order in decision.exits] == [49, 50]


def test_should_keep_the_untargeted_rest_under_the_stop() -> None:
    partial = plan(targets=(Target(Decimal(1), Decimal("0.3")),))

    _, decision = _run(partial, observe("5.25"))

    assert decision.exits == (_limit(ExitTag.TARGET_1, 30, "5.20"),)
    assert decision.stop == StopExit(70, Decimal("4.80"))


def test_should_skip_a_target_whose_quantity_rounds_to_zero() -> None:
    tiny = plan(targets=(Target(Decimal(1), Decimal("0.1")), Target(Decimal(2), Decimal("0.9"))))

    _, decision = _run(tiny, observe("5.45", entry_filled=5))

    assert decision.exits == (_limit(ExitTag.TARGET_2, 5, "5.40"),)


def test_should_manage_a_short_symmetrically() -> None:
    short = plan(direction=Direction.SHORT, stop="5.20")

    _, decision = _run(short, observe("4.79", direction=Direction.SHORT))

    assert decision.exits == (_limit(ExitTag.TARGET_1, 50, "4.80"),)
    assert decision.stop == StopExit(50, Decimal("5.20"))


# --- Breach of the stop ---------------------------------------------------------------------


def test_should_convert_an_unfilled_target_to_market_when_the_stop_is_breached() -> None:
    _, decision = _run(plan(), observe("5.21"), observe("4.79", minutes=2))

    assert decision.stop == StopExit(50, Decimal("4.80"))
    assert decision.exits == (_market(ExitTag.STOP_BREACH, 50),)


def test_should_keep_the_breach_exit_until_it_fills() -> None:
    exit_plan = plan()
    _, decision = _run(
        exit_plan,
        observe("5.21"),
        observe("4.79", minutes=2),
        observe("5.00", exit_fills={ExitTag.STOP_BREACH: 10}, minutes=3),
    )

    assert decision.exits == (_market(ExitTag.STOP_BREACH, 40),)


def test_should_breach_a_short_when_the_mark_rises_to_the_stop() -> None:
    short = plan(direction=Direction.SHORT, stop="5.20")

    _, decision = _run(
        short,
        observe("4.79", direction=Direction.SHORT),
        observe("5.20", direction=Direction.SHORT, minutes=2),
    )

    assert decision.exits == (_market(ExitTag.STOP_BREACH, 50),)


# --- Stop movement ----------------------------------------------------------------------------


def test_should_move_to_breakeven_after_the_first_target_fills() -> None:
    exit_plan = plan(breakeven=BreakevenMode.ENTRY_PRICE)

    progress, decision = _run(
        exit_plan, observe("5.21"), observe("5.25", exit_fills={ExitTag.TARGET_1: 50})
    )

    assert decision.stop == StopExit(50, Decimal("5.00"))
    assert decision.exits == ()
    assert progress.stop == Decimal("5.00")


def test_should_not_move_to_breakeven_on_a_partial_first_target() -> None:
    exit_plan = plan(breakeven=BreakevenMode.ENTRY_PRICE)

    _, decision = _run(
        exit_plan, observe("5.21"), observe("5.25", exit_fills={ExitTag.TARGET_1: 49})
    )

    assert decision.stop == StopExit(50, Decimal("4.80"))


def test_should_not_move_to_breakeven_when_disabled() -> None:
    _, decision = _run(plan(), observe("5.21"), observe("5.25", exit_fills={ExitTag.TARGET_1: 50}))

    assert decision.stop == StopExit(50, Decimal("4.80"))


def test_should_round_breakeven_to_the_protective_side() -> None:
    long_plan = plan(breakeven=BreakevenMode.ENTRY_PRICE)
    short_plan = plan(direction=Direction.SHORT, stop="5.20", breakeven=BreakevenMode.ENTRY_PRICE)

    long_progress, _ = _run(
        long_plan,
        observe("5.21", average_entry="5.003"),
        observe("5.25", average_entry="5.003", exit_fills={ExitTag.TARGET_1: 50}),
    )
    short_progress, _ = _run(
        short_plan,
        observe("4.75", average_entry="5.003", direction=Direction.SHORT),
        observe(
            "4.75",
            average_entry="5.003",
            direction=Direction.SHORT,
            exit_fills={ExitTag.TARGET_1: 50},
        ),
    )

    assert long_progress.stop == Decimal("5.01")
    assert short_progress.stop == Decimal("5.00")


# --- Time exit --------------------------------------------------------------------------------


def test_should_close_everything_once_at_exit_by() -> None:
    exit_plan = plan()
    _, before = _run(exit_plan, observe("5.21"), observe("5.25", exit_fills={ExitTag.TARGET_1: 50}))
    assert before.stop == StopExit(50, Decimal("4.80"))

    progress, decision = _run(
        exit_plan, observe("5.21"), at_exit_by(observe("5.25", exit_fills={ExitTag.TARGET_1: 50}))
    )

    assert progress.status is PlanStatus.EXITING
    assert decision.stop is None
    assert decision.exits == (_market(ExitTag.TIME, 50),)


def test_should_finish_when_the_time_exit_fills() -> None:
    progress, decision = _run(
        plan(),
        at_exit_by(observe("5.10")),
        at_exit_by(observe("5.10", exit_fills={ExitTag.TIME: 100})),
    )

    assert progress.status is PlanStatus.DONE
    assert (decision.stop, decision.exits) == (None, ())


# --- Suspension -------------------------------------------------------------------------------


def test_should_suspend_and_cap_the_stop_when_the_position_changes_outside_the_plan() -> None:
    progress, decision = _run(
        plan(), observe("5.05"), observe("5.05", position_quantity=70, minutes=2)
    )

    assert progress.status is PlanStatus.SUSPENDED
    assert decision.stop == StopExit(70, Decimal("4.80"))
    assert decision.exits == ()
    assert any("70" in reason for reason in decision.reasons)


def test_should_stay_suspended_after_the_divergence() -> None:
    _, decision = _run(
        plan(),
        observe("5.05", position_quantity=70),
        observe("5.45", position_quantity=70, minutes=2),
        at_exit_by(observe("5.45", position_quantity=60)),
    )

    assert decision.stop == StopExit(60, Decimal("4.80"))
    assert decision.exits == ()


def test_should_suspend_when_the_stop_is_on_the_wrong_side() -> None:
    progress, decision = _run(
        plan(),
        observe("4.75", average_entry="4.70"),
        observe("5.50", average_entry="4.70", minutes=2),
    )

    assert progress.status is PlanStatus.SUSPENDED
    assert progress.targets_triggered == 0
    assert decision.exits == ()


def test_should_suspend_when_the_entry_exceeds_the_maximum_quantity() -> None:
    progress, _ = _run(plan(max_quantity=80), observe("5.05"))

    assert progress.status is PlanStatus.SUSPENDED


def test_should_suspend_without_stop_when_the_direction_differs() -> None:
    progress, decision = _run(plan(), observe("5.05", direction=Direction.SHORT))

    assert progress.status is PlanStatus.SUSPENDED
    assert decision.stop is None


def test_should_suspend_when_a_position_appears_without_entry_fills() -> None:
    progress, decision = _run(plan(), observe("5.05", entry_filled=0, position_quantity=30))

    assert progress.status is PlanStatus.SUSPENDED
    assert decision.stop == StopExit(30, Decimal("4.80"))


# --- Done and handoff -------------------------------------------------------------------------


def test_should_be_done_when_the_stop_fills() -> None:
    progress, decision = _run(
        plan(), observe("5.05"), observe("4.70", exit_fills={ExitTag.STOP: 100}, minutes=2)
    )

    assert progress.status is PlanStatus.DONE
    assert (decision.stop, decision.exits) == (None, ())


def test_should_want_nothing_after_handoff() -> None:
    exit_plan = plan()
    progress, _ = _run(exit_plan, observe("5.21"))

    handed = handoff(progress)
    later, decision = step(exit_plan, handed, observe("4.50", minutes=5))

    assert later.status is PlanStatus.HANDED_OFF
    assert (decision.stop, decision.exits) == (None, ())


def test_should_refuse_a_handoff_of_a_finished_plan() -> None:
    progress, _ = _run(plan(), observe("4.70", exit_fills={ExitTag.STOP: 100}))

    with pytest.raises(HybridRuleError):
        handoff(progress)


# --- Determinism and inputs -------------------------------------------------------------------


def test_should_give_the_same_decision_when_a_step_is_repeated() -> None:
    exit_plan = plan(breakeven=BreakevenMode.ENTRY_PRICE)
    observation = observe("4.79", exit_fills={ExitTag.TARGET_1: 10}, minutes=2)
    progress, _ = _run(exit_plan, observe("5.45"))

    once, first = step(exit_plan, progress, observation)
    twice, second = step(exit_plan, once, observation)

    assert first == second
    assert once == twice


@pytest.mark.parametrize(
    "overrides",
    [
        {"at": datetime(2026, 12, 18, 15, 0)},
        {"mark": Decimal(0)},
        {"mark": 5.0},
        {"symbol": "ABCD"},
        {"position_quantity": -1},
        {"entry_filled": -1},
        {"exit_fills": {ExitTag.STOP: -1}},
        {"exit_fills": {"STOP": 1}},
        {"average_entry": None},
        {"position_direction": None},
    ],
    ids=lambda overrides: next(iter(overrides)),
)
def test_should_refuse_an_invalid_observation(overrides: dict[str, object]) -> None:
    with pytest.raises(HybridRuleError):
        step(plan(), HybridProgress.start(plan()), replace(observe("5.05"), **overrides))  # type: ignore[arg-type]


# --- No oversell, on generated sequences ------------------------------------------------------


@pytest.mark.parametrize("seed", range(40))
@pytest.mark.parametrize("direction", [Direction.LONG, Direction.SHORT])
def test_should_never_want_more_than_the_position_on_random_paths(
    seed: int, direction: Direction
) -> None:
    rng = random.Random(seed)  # noqa: S311 - seeded test paths, not cryptography
    exit_plan = plan(
        direction=direction,
        stop="4.80" if direction is Direction.LONG else "5.20",
        breakeven=rng.choice(list(BreakevenMode)),
        targets=(Target(Decimal(1), Decimal("0.4")), Target(Decimal(2), Decimal("0.4"))),
    )
    sign = 1 if direction is Direction.LONG else -1
    target_entry = rng.randint(1, 150)
    entry_filled = 0
    fills: dict[ExitTag, int] = {}
    mark = Decimal("5.00")
    progress = HybridProgress.start(exit_plan)
    decision = ExitDecision.empty(progress.status)
    for minute in range(1, 80):
        # simultaneous random fills of every desired order (worst case: all fill at once)
        position = entry_filled - sum(fills.values())
        if decision.stop is not None and rng.random() < 0.3:
            fills[ExitTag.STOP] = fills.get(ExitTag.STOP, 0) + rng.randint(
                1, decision.stop.quantity
            )
        for exit_order in decision.exits:
            if rng.random() < 0.5:
                fills[exit_order.tag] = fills.get(exit_order.tag, 0) + rng.randint(
                    1, exit_order.quantity
                )
        position = entry_filled - sum(fills.values())
        assert position >= 0, "oversold"
        if entry_filled < target_entry and rng.random() < 0.5:
            entry_filled = min(target_entry, entry_filled + rng.randint(1, 60))
        position = entry_filled - sum(fills.values())
        mark = max(
            Decimal("4.00"), min(Decimal("6.00"), mark + sign * Decimal(rng.randint(-8, 9)) / 100)
        )
        observation = observe(
            str(mark),
            entry_filled=entry_filled,
            entry_done=entry_filled == target_entry,
            exit_fills=fills,
            position_quantity=position,
            direction=direction,
            minutes=minute,
        )
        observation = (
            observation if minute < 70 else replace(observation, at=at_exit_by(observation).at)
        )
        progress, decision = step(exit_plan, progress, observation)
        wanted = (decision.stop.quantity if decision.stop else 0) + sum(
            e.quantity for e in decision.exits
        )
        assert wanted <= position
        assert all(e.quantity >= 1 for e in decision.exits)
        assert decision.stop is None or decision.stop.quantity >= 1
    assert progress.status in {PlanStatus.DONE, PlanStatus.EXITING, PlanStatus.ARMED}
