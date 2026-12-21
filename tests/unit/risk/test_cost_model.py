from decimal import Decimal

import pytest

from trading_bot_lab.config import load_lab_config
from trading_bot_lab.config.models import CostAssumptions, ShortAssumptions
from trading_bot_lab.domain.trading import Decision, Side
from trading_bot_lab.risk.costs import CostEstimate, cost_estimate
from trading_bot_lab.risk.limits import RiskLimits
from trading_bot_lab.risk.policy import RiskPolicy, ShortAvailability, short_availability

from ..config.test_loader import REPOSITORY_CONFIG_DIR
from .builders import DECIDED_AT, entry, snapshot

CONFIG = load_lab_config(REPOSITORY_CONFIG_DIR)
REPOSITORY_COSTS = CONFIG.backtest.costs


def _costs(**overrides: object) -> CostAssumptions:
    return REPOSITORY_COSTS.model_copy(update=overrides)


def test_should_fold_half_the_spread_into_adverse_slippage() -> None:
    estimate = cost_estimate(REPOSITORY_COSTS)

    assert estimate is not None
    assert estimate.adverse_slippage_bps == Decimal("30")
    assert estimate.slippage(Decimal("5.25")) == Decimal("0.01575")
    assert estimate.commission_per_share == Decimal("0.005")
    assert estimate.min_commission_per_order == Decimal("1.00")
    assert estimate.regulatory_fee_per_share_sold == Decimal("0.0003")
    assert estimate.locate_cost_bps == Decimal("100")


@pytest.mark.parametrize(
    "field",
    [
        "commission_per_share",
        "min_commission_per_order",
        "regulatory_fee_per_share_sold",
        "spread_estimate_bps",
        "adverse_slippage_bps",
    ],
)
def test_should_have_no_estimate_when_a_required_cost_is_unknown(field: str) -> None:
    assert cost_estimate(_costs(**{field: None})) is None


def test_should_keep_an_estimate_without_locate_when_only_the_locate_is_unknown() -> None:
    estimate = cost_estimate(_costs(locate_cost_bps=None))

    assert estimate is not None
    assert estimate.locate_cost_bps is None


def test_should_price_the_locate_as_a_percentage_of_the_price() -> None:
    estimate = cost_estimate(REPOSITORY_COSTS)

    assert estimate is not None
    assert estimate.locate(Decimal("5.25")) == Decimal("0.0525")


def test_should_charge_no_locate_when_it_is_unknown() -> None:
    estimate = cost_estimate(_costs(locate_cost_bps=None))

    assert estimate is not None
    assert estimate.locate(Decimal("5.25")) == Decimal(0)


def test_should_refuse_a_negative_locate() -> None:
    with pytest.raises(ValueError, match="locate_cost_bps"):
        CostEstimate(Decimal(0), Decimal(0), Decimal(0), Decimal(0), Decimal(-1))


@pytest.mark.parametrize(
    ("assumed", "expected"),
    [(True, ShortAvailability.AVAILABLE), (False, ShortAvailability.UNKNOWN)],
)
def test_should_derive_short_availability_from_the_assumption(
    assumed: bool, expected: ShortAvailability
) -> None:
    short = ShortAssumptions(availability_source=None, assume_unlimited_locates=assumed)

    assert short_availability(short) is expected


# --- Worked examples with the repository configuration ---------------------------------------

POLICY = RiskPolicy(RiskLimits.from_config(CONFIG.risk))


@pytest.mark.parametrize(
    ("side", "stop", "per_share", "quantity"),
    [(Side.BUY, "5.00", "0.29105", 44), (Side.SELL, "5.50", "0.34505", 37)],
    ids=["long", "short"],
)
def test_should_size_the_worked_examples_with_repository_costs(
    side: Side, stop: str, per_share: str, quantity: int
) -> None:
    assessment = POLICY.evaluate(
        entry(side=side, stop_loss=stop),
        snapshot(),
        costs=cost_estimate(REPOSITORY_COSTS),
        reference_price=None,
        short_availability=short_availability(CONFIG.backtest.short),
        decided_at=DECIDED_AT,
    )

    assert assessment.decision.decision is Decision.ALLOW
    assert assessment.sizing is not None
    assert assessment.sizing.per_share_risk == Decimal(per_share)
    assert assessment.decision.authorised_quantity == quantity
