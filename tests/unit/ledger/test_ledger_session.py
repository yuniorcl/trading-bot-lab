from datetime import date
from decimal import Decimal

import pytest

from trading_bot_lab.domain.orders import Order, OrderStatus
from trading_bot_lab.domain.trading import Decision
from trading_bot_lab.ledger.ledger import ExecutionLedger, LedgerError
from trading_bot_lab.risk.costs import CostEstimate
from trading_bot_lab.risk.limits import RiskLimits
from trading_bot_lab.risk.policy import RiskPolicy, ShortAvailability

from .builders import (
    DAY,
    DECIDED_AT,
    EQUITY,
    SUBMITTED_AT,
    close_assessment,
    close_intent,
    entry_intent,
    fill,
    ledger,
    open_position,
    submitted,
)

NEXT_DAY = date(2026, 12, 21)


def test_should_not_raise_equity_with_unrealized_gains() -> None:
    book = ledger()
    open_position(book)

    book.mark("CSBR", Decimal("6.00"))

    state = book.snapshot(data_stale=False)
    assert state.open_positions[0].mark == Decimal("6.00")
    assert state.equity == EQUITY - Decimal("1.00")  # only the entry commission is realized


def test_should_move_the_recorded_stop() -> None:
    book = ledger()
    open_position(book)

    book.move_stop("CSBR", Decimal("5.25"))

    assert book.snapshot(data_stale=False).open_positions[0].stop == Decimal("5.25")


@pytest.mark.parametrize("price", [Decimal(0), Decimal("NaN"), 5.30])
def test_should_refuse_an_invalid_mark_or_stop(price: object) -> None:
    book = ledger()
    open_position(book)
    before = book.snapshot(data_stale=False)

    with pytest.raises(LedgerError):
        book.mark("CSBR", price)  # type: ignore[arg-type]
    with pytest.raises(LedgerError):
        book.move_stop("CSBR", price)  # type: ignore[arg-type]
    assert book.snapshot(data_stale=False) == before


def test_should_refuse_marks_and_stops_for_a_symbol_without_position() -> None:
    book = ledger()

    with pytest.raises(LedgerError, match="ABCD"):
        book.mark("ABCD", Decimal("1.00"))
    with pytest.raises(LedgerError, match="ABCD"):
        book.move_stop("ABCD", Decimal("1.00"))


def test_should_keep_the_latch_until_the_next_session() -> None:
    book = ledger()
    intent = open_position(book)
    exit_intent = close_intent()
    book.record_submission(submitted(exit_intent), close_assessment(exit_intent))
    book.record_status("c1", OrderStatus.ACCEPTED)
    book.record_fill(fill("fc1", exit_intent, 48, "5.00", seconds=60))
    book.latch_daily_loss()
    assert book.snapshot(data_stale=False).daily_loss_latched
    realized = book.realized_net_total

    book.start_session(NEXT_DAY)

    state = book.snapshot(data_stale=False)
    assert not state.daily_loss_latched
    assert state.realized_net_today == Decimal(0)
    assert state.session_day == NEXT_DAY
    assert state.equity == EQUITY + realized
    assert intent.symbol == "CSBR"


@pytest.mark.parametrize("day", [DAY, date(2026, 12, 17)], ids=["same", "earlier"])
def test_should_refuse_a_session_that_is_not_later(day: date) -> None:
    book = ledger()
    book.latch_daily_loss()

    with pytest.raises(LedgerError, match="not after"):
        book.start_session(day)
    assert book.daily_loss_latched


def test_should_pass_the_stale_data_flag_through() -> None:
    assert ledger().snapshot(data_stale=True).data_stale


def test_should_refuse_invalid_construction() -> None:
    with pytest.raises(LedgerError):
        ExecutionLedger(initial_equity=Decimal(0), session_day=DAY)
    with pytest.raises(LedgerError):
        ExecutionLedger(initial_equity=EQUITY, session_day=DECIDED_AT)


# --- End to end with the risk policy ------------------------------------------------------

ASSUMED_COSTS = CostEstimate(
    commission_per_share=Decimal("0.005"),
    min_commission_per_order=Decimal("1.00"),
    adverse_slippage_bps=Decimal("10"),
    regulatory_fee_per_share_sold=Decimal("0.0002"),
    locate_cost_per_share=None,
)
LIMITS = RiskLimits(
    max_risk_per_trade=Decimal("15.00"),
    daily_loss_limit=Decimal("35.00"),
    max_concurrent_symbols=2,
    max_symbol_price=Decimal("8.00"),
    max_gross_exposure_equity_multiple=Decimal("1.00"),
    max_position_equity_fraction=Decimal("0.25"),
)


def test_should_close_the_loop_between_risk_and_ledger() -> None:
    policy = RiskPolicy(LIMITS)
    book = ledger()
    intent = entry_intent(quantity=1000)

    first = policy.evaluate(
        intent,
        book.snapshot(data_stale=False),
        costs=ASSUMED_COSTS,
        reference_price=None,
        short_availability=ShortAvailability.UNKNOWN,
        decided_at=DECIDED_AT,
    )
    order = Order.submit(intent, first.decision, SUBMITTED_AT)
    book.record_submission(order, first)
    book.record_status(intent.client_order_id, OrderStatus.ACCEPTED)
    book.record_fill(fill("f1", intent, 48, "5.25"))

    assert first.decision.authorised_quantity == 48
    state = book.snapshot(data_stale=False)
    assert state.open_positions[0].quantity == 48
    assert state.pending_entries == ()

    again = policy.evaluate(
        entry_intent(client_order_id="e2", quantity=1000),
        state,
        costs=ASSUMED_COSTS,
        reference_price=None,
        short_availability=ShortAvailability.UNKNOWN,
        decided_at=DECIDED_AT,
    )
    assert again.decision.decision is Decision.REJECT
    assert any("already has a position" in reason for reason in again.decision.reasons)
