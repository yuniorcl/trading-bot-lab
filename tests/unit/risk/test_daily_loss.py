from decimal import Decimal

import pytest

from trading_bot_lab.risk.daily_loss import committed_loss, day_loss, headroom

from .builders import (
    ASSUMED_COSTS,
    LIMITS,
    ZERO_COSTS,
    long_position,
    pending_entry,
    short_position,
    snapshot,
)

# --- Day loss -----------------------------------------------------------------------------


def test_should_add_realized_loss_and_unrealized_loss_at_the_mark() -> None:
    state = snapshot(
        realized_net_today=Decimal("-20"), open_positions=(long_position(mark="5.10"),)
    )

    assert day_loss(state, None) == Decimal("27.20")


def test_should_ignore_unrealized_gains() -> None:
    state = snapshot(
        realized_net_today=Decimal("-20"), open_positions=(long_position(mark="5.40"),)
    )

    assert day_loss(state, None) == Decimal("20")


def test_should_measure_short_losses_when_the_mark_rises() -> None:
    state = snapshot(open_positions=(short_position(mark="4.10"),))

    assert day_loss(state, None) == Decimal("5.00")


def test_should_let_gains_offset_losses() -> None:
    state = snapshot(realized_net_today=Decimal("10"))

    assert day_loss(state, None) == Decimal("-10")
    assert headroom(state, None, LIMITS) == Decimal("45")


def test_should_not_count_pending_reserves_in_day_loss() -> None:
    state = snapshot(pending_entries=(pending_entry(reserved="30.00"),))

    assert day_loss(state, None) == Decimal(0)


def test_should_add_estimated_exit_costs_when_costs_are_known() -> None:
    state = snapshot(open_positions=(long_position(mark="5.10"),))

    # 48 x 0.15 + slippage 48 x 0.0051 + commission max(1.00, 0.24) + sell fee 48 x 0.0002
    assert day_loss(state, ASSUMED_COSTS) == Decimal("7.20") + Decimal("0.2448") + Decimal(
        "1.00"
    ) + Decimal("0.0096")


def test_should_not_charge_sell_fee_when_closing_a_short() -> None:
    state = snapshot(open_positions=(short_position(mark="4.10"),))

    # 50 x 0.10 + slippage 50 x 0.0041 + commission max(1.00, 0.25); the exit is a buy
    assert day_loss(state, ASSUMED_COSTS) == Decimal("5.00") + Decimal("0.2050") + Decimal("1.00")


# --- Committed loss and headroom ----------------------------------------------------------


def test_should_count_the_stop_distance_once_when_position_is_under_water() -> None:
    state = snapshot(open_positions=(long_position(mark="5.20"),))

    assert committed_loss(state, ZERO_COSTS) == Decimal("12.00")
    assert headroom(state, ZERO_COSTS, LIMITS) == Decimal("23.00")


def test_should_use_the_mark_when_price_gapped_through_the_stop() -> None:
    state = snapshot(open_positions=(long_position(mark="4.90"),))

    assert committed_loss(state, ZERO_COSTS) == Decimal("16.80")


def test_should_use_the_mark_when_a_short_gapped_through_its_stop() -> None:
    state = snapshot(open_positions=(short_position(stop="4.20", mark="4.30"),))

    assert committed_loss(state, ZERO_COSTS) == Decimal("15.00")


def test_should_add_reserves_and_realized_result_to_committed_loss() -> None:
    state = snapshot(
        realized_net_today=Decimal("-6"),
        open_positions=(long_position(mark="5.20"),),
        pending_entries=(pending_entry(reserved="10.00"),),
    )

    assert committed_loss(state, ZERO_COSTS) == Decimal("28.00")
    assert headroom(state, ZERO_COSTS, LIMITS) == Decimal("7.00")


def test_should_count_the_stop_distance_when_the_position_is_in_profit() -> None:
    position = long_position(average_entry="5.25", stop="5.00", mark="6.00")
    state = snapshot(open_positions=(position,))

    assert committed_loss(state, ZERO_COSTS) == Decimal("12.00")


@pytest.mark.parametrize("stop", ["5.25", "5.50"], ids=["breakeven", "locked-gain"])
def test_should_commit_no_loss_when_the_stop_is_at_breakeven_or_beyond(stop: str) -> None:
    position = long_position(average_entry="5.25", stop=stop, mark="6.00")
    state = snapshot(open_positions=(position,))

    assert committed_loss(state, ZERO_COSTS) == Decimal(0)


@pytest.mark.parametrize("costs", [None, ZERO_COSTS])
def test_should_have_full_headroom_on_a_fresh_day(costs: object) -> None:
    assert headroom(snapshot(), costs, LIMITS) == Decimal("35.00")  # type: ignore[arg-type]
