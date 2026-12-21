from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from trading_bot_lab.config import load_lab_config
from trading_bot_lab.domain.trading import Direction
from trading_bot_lab.risk.costs import CostEstimate
from trading_bot_lab.risk.limits import RiskLimits, RiskLimitsError
from trading_bot_lab.risk.snapshot import (
    InvalidSnapshotError,
    OpenPosition,
    PendingClose,
    PendingEntry,
)

from .builders import (
    ASSUMED_COSTS,
    long_position,
    pending_close,
    pending_entry,
    short_position,
    snapshot,
)

CONFIG_DIR = Path(__file__).resolve().parents[3] / "config"


# --- Limits -------------------------------------------------------------------------------


def test_should_copy_limits_when_config_is_the_default() -> None:
    limits = RiskLimits.from_config(load_lab_config(CONFIG_DIR).risk)

    assert limits == RiskLimits(
        max_risk_per_trade=Decimal("15.00"),
        daily_loss_limit=Decimal("35.00"),
        max_concurrent_symbols=2,
        max_symbol_price=Decimal("8.00"),
        max_gross_exposure_equity_multiple=Decimal("1.00"),
        max_position_equity_fraction=Decimal("0.25"),
    )


@pytest.mark.parametrize(
    ("switch", "value"),
    [
        ("allow_average_down", True),
        ("allow_add_to_position", True),
        ("allow_reversal", True),
        ("require_stop_plan", False),
        ("reserve_pending_entry_risk", False),
        ("block_on_unknown_cost", False),
        ("block_on_unknown_short_availability", False),
        ("block_on_unknown_order_state", False),
        ("daily_limit_latched", False),
        ("allow_protective_reductions_when_blocked", False),
    ],
)
def test_should_refuse_config_when_a_switch_is_unsupported(switch: str, value: bool) -> None:
    config = load_lab_config(CONFIG_DIR).risk.model_copy(update={switch: value})

    with pytest.raises(RiskLimitsError, match=switch):
        RiskLimits.from_config(config)


# --- Costs --------------------------------------------------------------------------------


def test_should_compute_adverse_slippage_from_bps() -> None:
    assert ASSUMED_COSTS.slippage(Decimal("5.25")) == Decimal("0.00525")


@pytest.mark.parametrize(
    "field",
    [
        "commission_per_share",
        "min_commission_per_order",
        "adverse_slippage_bps",
        "regulatory_fee_per_share_sold",
    ],
)
@pytest.mark.parametrize("value", [Decimal("-0.01"), Decimal("NaN"), 0.005, None])
def test_should_reject_cost_estimate_when_a_required_value_is_invalid(
    field: str, value: object
) -> None:
    fields: dict[str, object] = {
        "commission_per_share": Decimal("0.005"),
        "min_commission_per_order": Decimal("1.00"),
        "adverse_slippage_bps": Decimal("10"),
        "regulatory_fee_per_share_sold": Decimal("0.0002"),
        "locate_cost_per_share": None,
        field: value,
    }

    with pytest.raises(ValueError, match=field):
        CostEstimate(**fields)  # type: ignore[arg-type]


def test_should_allow_unknown_locate_cost() -> None:
    assert ASSUMED_COSTS.locate_cost_per_share is None


# --- Snapshot -----------------------------------------------------------------------------


def test_should_create_snapshot_when_rows_are_consistent() -> None:
    state = snapshot(
        open_positions=(long_position(), short_position()),
        pending_entries=(pending_entry(),),
        pending_closes=(pending_close(),),
    )

    assert state.symbols_in_use == frozenset({"CSBR", "ABCD", "WXYZ"})


@pytest.mark.parametrize(
    "overrides",
    [
        {"equity": Decimal(0)},
        {"equity": 3000.0},
        {"realized_net_today": Decimal("NaN")},
        {"session_day": datetime(2026, 12, 18)},
        {"open_positions": [long_position()]},
        {"daily_loss_latched": "no"},
    ],
    ids=["zero-equity", "float-equity", "nan-pnl", "datetime-day", "list-rows", "text-flag"],
)
def test_should_reject_snapshot_when_a_field_is_invalid(overrides: dict[str, object]) -> None:
    with pytest.raises(InvalidSnapshotError):
        snapshot(**overrides)


def test_should_reject_snapshot_when_a_symbol_repeats_within_a_collection() -> None:
    with pytest.raises(InvalidSnapshotError, match="CSBR"):
        snapshot(open_positions=(long_position(), long_position()))
    with pytest.raises(InvalidSnapshotError, match="WXYZ"):
        snapshot(pending_entries=(pending_entry(), pending_entry()))


def test_should_accept_a_partially_filled_entry_as_position_and_pending_entry() -> None:
    state = snapshot(
        open_positions=(long_position(quantity=20),),
        pending_entries=(pending_entry(symbol="CSBR"),),
    )

    assert state.symbols_in_use == frozenset({"CSBR"})


def test_should_reject_snapshot_when_position_and_pending_entry_have_opposite_directions() -> None:
    with pytest.raises(InvalidSnapshotError, match="CSBR"):
        snapshot(
            open_positions=(short_position(symbol="CSBR"),),
            pending_entries=(pending_entry(symbol="CSBR"),),
        )


def test_should_reject_snapshot_when_pending_closes_exceed_the_position() -> None:
    with pytest.raises(InvalidSnapshotError, match="close"):
        snapshot(
            open_positions=(long_position(quantity=48),),
            pending_closes=(pending_close(quantity=49),),
        )
    with pytest.raises(InvalidSnapshotError, match="close"):
        snapshot(pending_closes=(pending_close(symbol="NONE"),))


@pytest.mark.parametrize(
    "row",
    [
        lambda: OpenPosition(
            "CSBR", Direction.LONG, 0, Decimal("5.25"), Decimal("5.00"), Decimal("5.20")
        ),
        lambda: OpenPosition(
            "csbr", Direction.LONG, 48, Decimal("5.25"), Decimal("5.00"), Decimal("5.20")
        ),
        lambda: OpenPosition(
            "CSBR", Direction.LONG, 48, Decimal("5.25"), Decimal("5.00"), Decimal(0)
        ),
        lambda: PendingEntry("CSBR", Direction.LONG, 10, Decimal("5.25"), Decimal("-1")),
        lambda: PendingEntry("CSBR", "LONG", 10, Decimal("5.25"), Decimal("1")),  # type: ignore[arg-type]
        lambda: PendingClose("CSBR", 0),
    ],
    ids=[
        "zero-qty",
        "bad-symbol",
        "zero-mark",
        "negative-reserve",
        "text-direction",
        "zero-close",
    ],
)
def test_should_reject_row_when_it_violates_its_contract(row: object) -> None:
    with pytest.raises(InvalidSnapshotError):
        row()  # type: ignore[operator]


def test_should_accept_session_day_as_a_date() -> None:
    assert snapshot().session_day == date(2026, 12, 18)


@pytest.mark.parametrize(
    ("direction", "stop"),
    [
        (Direction.LONG, "5.25"),
        (Direction.LONG, "5.40"),
        (Direction.SHORT, "5.25"),
        (Direction.SHORT, "5.10"),
    ],
    ids=["long-breakeven", "long-locked-gain", "short-breakeven", "short-locked-gain"],
)
def test_should_accept_position_when_stop_was_moved_to_breakeven_or_beyond(
    direction: Direction, stop: str
) -> None:
    position = OpenPosition("CSBR", direction, 48, Decimal("5.25"), Decimal(stop), Decimal("5.30"))

    assert position.stop == Decimal(stop)
