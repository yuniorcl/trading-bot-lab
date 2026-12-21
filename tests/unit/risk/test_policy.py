from decimal import Decimal

import pytest

from trading_bot_lab.domain.trading import Decision, OrderType, Side
from trading_bot_lab.risk.costs import CostEstimate
from trading_bot_lab.risk.policy import BindingCap, RiskAssessment, RiskPolicy, ShortAvailability
from trading_bot_lab.risk.snapshot import RiskSnapshot

from .builders import (
    ASSUMED_COSTS,
    DECIDED_AT,
    LIMITS,
    ZERO_COSTS,
    close,
    entry,
    long_position,
    pending_close,
    pending_entry,
    short_position,
    snapshot,
)

POLICY = RiskPolicy(LIMITS)
SHORT_COSTS = CostEstimate(
    commission_per_share=Decimal("0.005"),
    min_commission_per_order=Decimal("1.00"),
    adverse_slippage_bps=Decimal("10"),
    regulatory_fee_per_share_sold=Decimal("0.0002"),
    locate_cost_bps=Decimal("100"),
)


def _evaluate(
    intent: object,
    state: RiskSnapshot | None = None,
    *,
    costs: CostEstimate | None = ASSUMED_COSTS,
    reference_price: Decimal | None = None,
    short_availability: ShortAvailability = ShortAvailability.UNKNOWN,
) -> RiskAssessment:
    return POLICY.evaluate(
        intent,  # type: ignore[arg-type]
        state or snapshot(),
        costs=costs,
        reference_price=reference_price,
        short_availability=short_availability,
        decided_at=DECIDED_AT,
    )


def _reasons(assessment: RiskAssessment) -> str:
    return " | ".join(assessment.decision.reasons)


# --- Sizing -------------------------------------------------------------------------------


def test_should_size_the_worked_example() -> None:
    assessment = _evaluate(entry(quantity=1000))

    assert assessment.decision.decision is Decision.ALLOW
    assert assessment.decision.authorised_quantity == 48
    assert assessment.decision.client_order_id == "run1-0001"
    assert assessment.decision.decided_at == DECIDED_AT
    assert assessment.reserved_risk == Decimal("14.98160")
    sizing = assessment.sizing
    assert sizing is not None
    assert sizing.entry_price == Decimal("5.25")
    assert sizing.per_share_risk == Decimal("0.27045")
    assert sizing.fixed_costs == Decimal("2.00")
    assert sizing.budget == Decimal("15.00")
    assert sizing.daily_headroom == Decimal("35.00")
    assert (sizing.risk_quantity, sizing.exposure_quantity, sizing.position_quantity) == (
        48,
        571,
        142,
    )
    assert sizing.binding_cap is BindingCap.RISK_BUDGET


def test_should_authorise_the_request_when_it_is_below_the_risk_size() -> None:
    assessment = _evaluate(entry(quantity=20))

    assert assessment.decision.authorised_quantity == 20
    assert assessment.reserved_risk == 20 * Decimal("0.27045") + Decimal("2.00")
    assert assessment.sizing is not None
    assert assessment.sizing.binding_cap is BindingCap.REQUEST


def test_should_cap_by_gross_exposure_when_room_is_small() -> None:
    state = snapshot(
        open_positions=(
            long_position(
                symbol="ABCD", quantity=500, mark="5.50", stop="5.24", average_entry="5.25"
            ),
        )
    )

    assessment = _evaluate(entry(limit_price="1.00", stop_loss="0.99", quantity=10000), state)

    assert assessment.sizing is not None
    assert assessment.sizing.binding_cap is BindingCap.GROSS_EXPOSURE
    assert assessment.decision.authorised_quantity == 250  # (3000 - 2750) / 1.00


def test_should_cap_by_position_size_when_stop_is_tight() -> None:
    assessment = _evaluate(
        entry(limit_price="1.00", stop_loss="0.99", quantity=10000), costs=ZERO_COSTS
    )

    assert assessment.sizing is not None
    assert assessment.sizing.binding_cap is BindingCap.POSITION_SIZE
    assert assessment.decision.authorised_quantity == 750  # 3000 x 0.25 / 1.00


def test_should_reject_when_the_budget_does_not_cover_one_share() -> None:
    # headroom 35 - 33 = 2.00, exactly the fixed costs: nothing left for any share
    assessment = _evaluate(entry(), snapshot(realized_net_today=Decimal("-33")))

    assert assessment.decision.decision is Decision.REJECT
    assert "risk budget" in _reasons(assessment)
    assert assessment.reserved_risk == Decimal(0)


def test_should_shrink_the_budget_to_the_daily_headroom() -> None:
    state = snapshot(realized_net_today=Decimal("-28"))

    assessment = _evaluate(entry(), state, costs=ZERO_COSTS)

    assert assessment.sizing is not None
    assert assessment.sizing.budget == Decimal("7")
    assert assessment.decision.authorised_quantity == 28  # 7 / 0.25


def test_should_reject_when_the_headroom_is_exhausted() -> None:
    state = snapshot(
        realized_net_today=Decimal("-34"), pending_entries=(pending_entry(reserved="1.00"),)
    )

    assessment = _evaluate(entry(symbol="ABCD"), state, costs=ZERO_COSTS)

    assert assessment.decision.decision is Decision.REJECT
    assert "risk budget" in _reasons(assessment)


# --- MARKET entries -----------------------------------------------------------------------


def test_should_size_a_market_entry_from_the_reference_price() -> None:
    assessment = _evaluate(
        entry(order_type=OrderType.MARKET, limit_price=None), reference_price=Decimal("5.25")
    )

    assert assessment.decision.authorised_quantity == 48
    assert assessment.sizing is not None
    assert assessment.sizing.entry_price == Decimal("5.25")


@pytest.mark.parametrize("reference_price", [None, Decimal(0), Decimal("NaN"), Decimal("4.90")])
def test_should_reject_a_market_entry_when_the_reference_price_is_missing_or_wrong(
    reference_price: Decimal | None,
) -> None:
    assessment = _evaluate(
        entry(order_type=OrderType.MARKET, limit_price=None), reference_price=reference_price
    )

    assert assessment.decision.decision is Decision.REJECT
    assert "reference price" in _reasons(assessment)


# --- Gates --------------------------------------------------------------------------------


def test_should_reject_when_costs_are_unknown() -> None:
    assessment = _evaluate(entry(), costs=None)

    assert assessment.decision.decision is Decision.REJECT
    assert "costs are unknown" in _reasons(assessment)


def test_should_list_every_reason_when_several_gates_fail() -> None:
    state = snapshot(data_stale=True)

    assessment = _evaluate(entry(limit_price="9.00", stop_loss="8.50"), state, costs=None)

    reasons = _reasons(assessment)
    assert assessment.decision.decision is Decision.REJECT
    assert "costs are unknown" in reasons
    assert "above the maximum symbol price" in reasons
    assert "data is stale" in reasons
    assert len(assessment.decision.reasons) == 3


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({"daily_loss_latched": True}, "daily loss limit is latched"),
        ({"realized_net_today": Decimal("-35")}, "daily loss limit reached"),
        ({"unknown_order_state": True}, "order state is unknown"),
        ({"data_stale": True}, "data is stale"),
    ],
)
def test_should_block_new_entries_when_the_account_is_blocked(
    overrides: dict[str, object], reason: str
) -> None:
    assessment = _evaluate(entry(), snapshot(**overrides))

    assert assessment.decision.decision is Decision.REJECT
    assert reason in _reasons(assessment)


def test_should_report_should_latch_when_the_day_loss_reaches_the_limit() -> None:
    assessment = _evaluate(entry(), snapshot(realized_net_today=Decimal("-35")))

    assert assessment.day_loss == Decimal("35")
    assert assessment.should_latch


def test_should_reject_a_third_symbol() -> None:
    state = snapshot(
        open_positions=(long_position(symbol="ABCD"),),
        pending_entries=(pending_entry(symbol="WXYZ"),),
    )

    assessment = _evaluate(entry(symbol="CSBR"), state)

    assert assessment.decision.decision is Decision.REJECT
    assert "concurrent symbols" in _reasons(assessment)


@pytest.mark.parametrize(
    "state",
    [
        snapshot(open_positions=(long_position(symbol="CSBR"),)),
        snapshot(pending_entries=(pending_entry(symbol="CSBR"),)),
    ],
    ids=["open", "pending"],
)
def test_should_reject_adding_to_a_symbol_in_use(state: RiskSnapshot) -> None:
    assessment = _evaluate(entry(symbol="CSBR"), state)

    assert assessment.decision.decision is Decision.REJECT
    assert "already has a position or pending entry" in _reasons(assessment)


@pytest.mark.parametrize("availability", [ShortAvailability.UNKNOWN, ShortAvailability.UNAVAILABLE])
def test_should_reject_a_short_when_availability_is_not_confirmed(
    availability: ShortAvailability,
) -> None:
    assessment = _evaluate(
        entry(side=Side.SELL, stop_loss="5.50"), costs=SHORT_COSTS, short_availability=availability
    )

    assert assessment.decision.decision is Decision.REJECT
    assert "short availability" in _reasons(assessment)


def test_should_reject_a_short_when_the_locate_cost_is_unknown() -> None:
    assessment = _evaluate(
        entry(side=Side.SELL, stop_loss="5.50"),
        costs=ASSUMED_COSTS,
        short_availability=ShortAvailability.AVAILABLE,
    )

    assert assessment.decision.decision is Decision.REJECT
    assert "locate cost" in _reasons(assessment)


def test_should_size_a_short_with_locate_and_sell_fee_when_available() -> None:
    assessment = _evaluate(
        entry(side=Side.SELL, stop_loss="5.50"),
        costs=SHORT_COSTS,
        short_availability=ShortAvailability.AVAILABLE,
    )

    assert assessment.sizing is not None
    # 0.25 + 0.00525 + 0.0055 + 0.01 + 0.0002 + 0.0525 (locate: 1 % of 5.25)
    assert assessment.sizing.per_share_risk == Decimal("0.32345")
    assert assessment.decision.authorised_quantity == 40  # floor(13 / 0.32345)


def test_should_ignore_short_availability_for_a_long() -> None:
    assessment = _evaluate(entry(), short_availability=ShortAvailability.UNAVAILABLE)

    assert assessment.decision.decision is Decision.ALLOW


# --- Closes -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "overrides",
    [{}, {"daily_loss_latched": True}, {"unknown_order_state": True}, {"data_stale": True}],
    ids=["normal", "latched", "unknown-state", "stale"],
)
def test_should_allow_a_protective_close_even_when_blocked(overrides: dict[str, object]) -> None:
    state = snapshot(open_positions=(long_position(quantity=48),), **overrides)

    assessment = _evaluate(close(quantity=30), state, costs=None)

    assert assessment.decision.decision is Decision.ALLOW
    assert assessment.decision.authorised_quantity == 30
    assert assessment.reserved_risk == Decimal(0)
    assert assessment.sizing is None


def test_should_close_a_short_with_a_buy() -> None:
    state = snapshot(open_positions=(short_position(symbol="CSBR", quantity=50),))

    assessment = _evaluate(close(side=Side.BUY, quantity=50), state)

    assert assessment.decision.authorised_quantity == 50


def test_should_reject_a_close_larger_than_the_position_minus_pending_closes() -> None:
    state = snapshot(
        open_positions=(long_position(quantity=48),), pending_closes=(pending_close(quantity=20),)
    )

    assessment = _evaluate(close(quantity=29), state)

    assert assessment.decision.decision is Decision.REJECT
    assert "reversal" in _reasons(assessment)


@pytest.mark.parametrize(
    "state",
    [snapshot(), snapshot(open_positions=(short_position(symbol="CSBR"),))],
    ids=["no-position", "opposite-direction"],
)
def test_should_reject_a_close_without_a_position_in_that_direction(state: RiskSnapshot) -> None:
    assessment = _evaluate(close(quantity=10), state)

    assert assessment.decision.decision is Decision.REJECT
    assert "no open" in _reasons(assessment)


def test_should_decide_the_same_way_when_inputs_are_the_same() -> None:
    assert _evaluate(entry()) == _evaluate(entry())
