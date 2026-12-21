from dataclasses import replace
from decimal import Decimal

import pytest

from trading_bot_lab.domain.orders import OrderStatus
from trading_bot_lab.domain.trading import Decision, InvalidTradingObjectError, RiskDecision, Side
from trading_bot_lab.ledger.ledger import ExecutionLedger, LedgerError
from trading_bot_lab.risk.snapshot import RiskSnapshot

from .builders import (
    DECIDED_AT,
    EQUITY,
    FIXED,
    PER_SHARE,
    close_assessment,
    close_intent,
    entry_assessment,
    entry_intent,
    fill,
    ledger,
    open_entry,
    open_position,
    submitted,
)


def _state(book: ExecutionLedger) -> RiskSnapshot:
    return book.snapshot(data_stale=False)


def _assert_unchanged(book: ExecutionLedger, before: RiskSnapshot) -> None:
    assert _state(book) == before


# --- Submission ---------------------------------------------------------------------------


def test_should_reserve_the_assessed_risk_when_an_entry_is_recorded() -> None:
    book = ledger()

    open_entry(book)

    (pending,) = _state(book).pending_entries
    assert (pending.symbol, pending.quantity, pending.entry_price) == ("CSBR", 48, Decimal("5.25"))
    assert pending.reserved_risk == Decimal("14.98160")


@pytest.mark.parametrize("status", [OrderStatus.ACCEPTED, OrderStatus.UNKNOWN])
def test_should_refuse_submission_when_order_is_not_submit_pending(status: OrderStatus) -> None:
    book = ledger()
    intent = entry_intent()
    order = submitted(intent).transition_to(status)

    with pytest.raises(LedgerError, match="SUBMIT_PENDING"):
        book.record_submission(order, entry_assessment(intent))
    assert _state(book) == _state(ledger())


def test_should_refuse_a_repeated_client_order_id() -> None:
    book = ledger()
    intent = open_entry(book)
    before = _state(book)

    with pytest.raises(LedgerError, match="already recorded"):
        book.record_submission(submitted(intent), entry_assessment(intent))
    _assert_unchanged(book, before)


def test_should_refuse_an_assessment_for_another_decision() -> None:
    book = ledger()
    intent = entry_intent(quantity=48)
    other = RiskDecision("e1", DECIDED_AT, Decision.ALLOW, 48, 40, ())
    assessment = replace(entry_assessment(intent), decision=other)

    with pytest.raises(LedgerError, match="decision"):
        book.record_submission(submitted(intent), assessment)


def test_should_refuse_an_entry_without_sizing() -> None:
    book = ledger()
    intent = entry_intent()

    with pytest.raises(LedgerError, match="sizing"):
        book.record_submission(submitted(intent), close_assessment(intent))


@pytest.mark.parametrize("filled", [False, True], ids=["pending", "open"])
def test_should_refuse_a_second_entry_for_a_symbol_in_use(filled: bool) -> None:
    book = ledger()
    first = open_entry(book)
    if filled:
        book.record_fill(fill("f1", first, 48, "5.25"))
    second = entry_intent(client_order_id="e2")
    before = _state(book)

    with pytest.raises(LedgerError, match="CSBR"):
        book.record_submission(submitted(second), entry_assessment(second))
    _assert_unchanged(book, before)


def test_should_refuse_a_close_without_a_position_in_its_direction() -> None:
    book = ledger()
    intent = close_intent()

    with pytest.raises(LedgerError, match="no open"):
        book.record_submission(submitted(intent), close_assessment(intent))


def test_should_refuse_a_close_beyond_what_is_left_to_close() -> None:
    book = ledger()
    open_position(book)
    first = close_intent("c1", quantity=30)
    book.record_submission(submitted(first), close_assessment(first))
    second = close_intent("c2", quantity=19)
    before = _state(book)

    with pytest.raises(LedgerError, match="left to close"):
        book.record_submission(submitted(second), close_assessment(second))
    _assert_unchanged(book, before)


# --- Status -------------------------------------------------------------------------------


def test_should_flag_unknown_order_state_until_the_order_leaves_unknown() -> None:
    book = ledger()
    intent = entry_intent()
    book.record_submission(submitted(intent), entry_assessment(intent))

    book.record_status("e1", OrderStatus.UNKNOWN)
    assert _state(book).unknown_order_state

    book.record_status("e1", OrderStatus.ACCEPTED)
    assert not _state(book).unknown_order_state


def test_should_refuse_status_for_an_unknown_order_or_illegal_move() -> None:
    book = ledger()
    open_entry(book)
    before = _state(book)

    with pytest.raises(LedgerError, match="nope"):
        book.record_status("nope", OrderStatus.CANCELLED)
    with pytest.raises(InvalidTradingObjectError):
        book.record_status("e1", OrderStatus.SUBMIT_PENDING)
    _assert_unchanged(book, before)


@pytest.mark.parametrize("terminal", [OrderStatus.CANCELLED, OrderStatus.EXPIRED])
def test_should_release_the_reserve_when_the_entry_ends(terminal: OrderStatus) -> None:
    book = ledger()
    open_entry(book)

    book.record_status("e1", terminal)

    assert _state(book).pending_entries == ()


def test_should_release_the_reserve_when_the_entry_is_rejected() -> None:
    book = ledger()
    intent = entry_intent()
    book.record_submission(submitted(intent), entry_assessment(intent))

    book.record_status("e1", OrderStatus.REJECTED)

    assert _state(book).pending_entries == ()
    assert book.order("e1").status is OrderStatus.REJECTED


# --- Fills and reservations ---------------------------------------------------------------


def test_should_shrink_the_reserve_and_open_a_position_when_partially_filled() -> None:
    book = ledger()
    intent = open_entry(book)

    book.record_fill(fill("f1", intent, 20, "5.25", commission="1.00"))

    state = _state(book)
    (pending,) = state.pending_entries
    assert pending.quantity == 28
    assert pending.reserved_risk == 28 * PER_SHARE + FIXED == Decimal("9.57260")
    (position,) = state.open_positions
    assert (position.symbol, position.quantity, position.average_entry) == (
        "CSBR",
        20,
        Decimal("5.25"),
    )
    assert (position.stop, position.mark) == (Decimal("5.00"), Decimal("5.25"))
    assert state.realized_net_today == Decimal("-1.00")


def test_should_keep_the_filled_part_when_a_partial_entry_is_cancelled() -> None:
    book = ledger()
    intent = open_entry(book)
    book.record_fill(fill("f1", intent, 20, "5.25"))

    book.record_status("e1", OrderStatus.CANCELLED)

    state = _state(book)
    assert state.pending_entries == ()
    assert state.open_positions[0].quantity == 20


def test_should_account_a_round_trip_net_of_commissions() -> None:
    book = ledger()
    open_position(book)
    exit_intent = close_intent()
    book.record_submission(submitted(exit_intent), close_assessment(exit_intent))
    book.record_status("c1", OrderStatus.ACCEPTED)

    book.record_fill(fill("fc1", exit_intent, 48, "5.50", seconds=60))

    state = _state(book)
    assert state.open_positions == ()
    assert state.pending_closes == ()
    assert state.realized_net_today == Decimal("10.00")
    assert state.equity == EQUITY + Decimal("10.00")
    assert book.position("CSBR") is None


def test_should_report_the_remaining_close_as_pending_close() -> None:
    book = ledger()
    open_position(book)
    exit_intent = close_intent(quantity=30)
    book.record_submission(submitted(exit_intent), close_assessment(exit_intent))
    book.record_status("c1", OrderStatus.ACCEPTED)
    assert _state(book).pending_closes[0].quantity == 30

    book.record_fill(fill("fc1", exit_intent, 10, "5.40"))

    state = _state(book)
    assert state.pending_closes[0].quantity == 20
    assert state.open_positions[0].quantity == 38


def test_should_account_a_short_round_trip() -> None:
    book = ledger()
    intent = open_entry(book, entry_intent(side=Side.SELL, quantity=50))
    book.record_fill(fill("f1", intent, 50, "5.25", commission="0"))
    cover = close_intent(side=Side.BUY, quantity=50)
    book.record_submission(submitted(cover), close_assessment(cover))
    book.record_status("c1", OrderStatus.ACCEPTED)

    book.record_fill(fill("f2", cover, 50, "5.35", commission="0"))

    assert _state(book).realized_net_today == Decimal("-5.00")


def test_should_refuse_a_fill_for_an_unknown_order() -> None:
    book = ledger()
    before = _state(book)

    with pytest.raises(LedgerError, match="e1"):
        book.record_fill(fill("f1", entry_intent(), 10, "5.25"))
    _assert_unchanged(book, before)


def test_should_leave_the_ledger_unchanged_when_the_order_refuses_a_fill() -> None:
    book = ledger()
    intent = open_entry(book)
    book.record_fill(fill("f1", intent, 40, "5.25"))
    before = _state(book)

    with pytest.raises(InvalidTradingObjectError):
        book.record_fill(fill("f2", intent, 9, "5.25"))  # 9 > 8 remaining
    with pytest.raises(InvalidTradingObjectError):
        book.record_fill(fill("f1", intent, 1, "5.25"))  # duplicate id
    _assert_unchanged(book, before)
    assert book.order("e1").filled_quantity == 40


def test_should_leave_the_ledger_unchanged_when_a_close_fill_would_reverse() -> None:
    book = ledger()
    open_position(book, quantity=48)
    exit_intent = close_intent(quantity=48)
    book.record_submission(submitted(exit_intent), close_assessment(exit_intent))
    book.record_status("c1", OrderStatus.ACCEPTED)
    book.record_fill(fill("fc1", exit_intent, 40, "5.50"))
    before = _state(book)

    with pytest.raises(InvalidTradingObjectError, match="exceeds"):
        book.record_fill(fill("fc2", exit_intent, 9, "5.50"))  # 9 > the 8 still held
    _assert_unchanged(book, before)


def test_should_not_accept_fills_after_the_order_is_terminal() -> None:
    book = ledger()
    intent = open_entry(book)
    book.record_status("e1", OrderStatus.CANCELLED)
    before = _state(book)

    with pytest.raises(InvalidTradingObjectError, match="cannot receive fills"):
        book.record_fill(fill("f1", intent, 10, "5.25"))
    _assert_unchanged(book, before)


def test_should_expose_recorded_orders() -> None:
    book = ledger()
    open_entry(book)

    assert book.order("e1").status is OrderStatus.ACCEPTED
    with pytest.raises(LedgerError):
        book.order("nope")
