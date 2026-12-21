from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from trading_bot_lab.domain.orders import Fill, Order, OrderStatus
from trading_bot_lab.domain.trading import (
    Decision,
    InvalidTradingObjectError,
    OrderIntent,
    OrderType,
    Origin,
    Purpose,
    RiskDecision,
    Side,
)

DECIDED_AT = datetime(2026, 12, 18, 14, 45, tzinfo=UTC)
SUBMITTED_AT = DECIDED_AT + timedelta(milliseconds=5)


def _intent(client_order_id: str = "run1-0001", quantity: int = 100) -> OrderIntent:
    return OrderIntent(
        client_order_id=client_order_id,
        symbol="CSBR",
        side=Side.BUY,
        purpose=Purpose.OPEN,
        quantity=quantity,
        order_type=OrderType.LIMIT,
        limit_price=Decimal("5.26"),
        stop_price=None,
        stop_loss=Decimal("5.00"),
        origin=Origin.strategy("first-pullback", "0.1.0", signal_id="sig-0001"),
    )


def _allow(authorised: int = 100, client_order_id: str = "run1-0001") -> RiskDecision:
    return RiskDecision(
        client_order_id=client_order_id,
        decided_at=DECIDED_AT,
        decision=Decision.ALLOW,
        requested_quantity=100,
        authorised_quantity=authorised,
        reasons=(),
    )


def _submitted(authorised: int = 100) -> Order:
    return Order.submit(_intent(), _allow(authorised), SUBMITTED_AT)


def _accepted(authorised: int = 100) -> Order:
    return _submitted(authorised).transition_to(OrderStatus.ACCEPTED)


def _fill(
    fill_id: str = "f1", quantity: int = 40, price: str = "5.25", **overrides: object
) -> Fill:
    fields: dict[str, object] = {
        "fill_id": fill_id,
        "client_order_id": "run1-0001",
        "symbol": "CSBR",
        "side": Side.BUY,
        "quantity": quantity,
        "price": Decimal(price),
        "commission": Decimal("0.35"),
        "filled_at": SUBMITTED_AT + timedelta(seconds=1),
    }
    fields.update(overrides)
    return Fill(**fields)  # type: ignore[arg-type]


# --- Submission ---------------------------------------------------------------------------


def test_should_submit_with_authorised_quantity_when_decision_allows_part() -> None:
    order = _submitted(authorised=60)

    assert order.status is OrderStatus.SUBMIT_PENDING
    assert order.quantity == 60
    assert order.filled_quantity == 0
    assert order.remaining_quantity == 60
    assert order.intent == _intent()


def test_should_not_submit_when_decision_is_reject() -> None:
    reject = RiskDecision(
        client_order_id="run1-0001",
        decided_at=DECIDED_AT,
        decision=Decision.REJECT,
        requested_quantity=100,
        authorised_quantity=0,
        reasons=("over budget",),
    )

    with pytest.raises(InvalidTradingObjectError, match="REJECT"):
        Order.submit(_intent(), reject, SUBMITTED_AT)


def test_should_not_submit_when_decision_belongs_to_another_intent() -> None:
    with pytest.raises(InvalidTradingObjectError, match="client_order_id"):
        Order.submit(_intent(), _allow(client_order_id="run1-0002"), SUBMITTED_AT)


def test_should_not_submit_when_decision_requested_another_quantity() -> None:
    with pytest.raises(InvalidTradingObjectError, match="requested"):
        Order.submit(_intent(quantity=50), _allow(authorised=50), SUBMITTED_AT)


@pytest.mark.parametrize(
    "submitted_at",
    [DECIDED_AT - timedelta(seconds=1), datetime(2026, 12, 18, 14, 45, 1)],
    ids=["before-decision", "naive"],
)
def test_should_not_submit_when_time_is_invalid(submitted_at: datetime) -> None:
    with pytest.raises(InvalidTradingObjectError):
        Order.submit(_intent(), _allow(), submitted_at)


# --- Transitions --------------------------------------------------------------------------


def test_should_not_fill_when_order_is_accepted() -> None:
    order = _accepted()

    assert order.status is OrderStatus.ACCEPTED
    assert order.filled_quantity == 0


@pytest.mark.parametrize(
    "target",
    [OrderStatus.ACCEPTED, OrderStatus.REJECTED, OrderStatus.CANCELLED, OrderStatus.EXPIRED],
)
def test_should_keep_unknown_open_when_order_state_is_unknown(target: OrderStatus) -> None:
    unknown = _submitted().transition_to(OrderStatus.UNKNOWN)

    assert unknown.status is OrderStatus.UNKNOWN
    assert not unknown.is_terminal
    assert unknown.transition_to(target).status is target


@pytest.mark.parametrize(
    ("path", "target"),
    [
        ((), OrderStatus.FILLED),
        ((), OrderStatus.PARTIALLY_FILLED),
        ((), OrderStatus.CANCELLED),
        ((), OrderStatus.SUBMIT_PENDING),
        ((OrderStatus.ACCEPTED,), OrderStatus.REJECTED),
        ((OrderStatus.ACCEPTED,), OrderStatus.UNKNOWN),
        ((OrderStatus.ACCEPTED, OrderStatus.CANCELLED), OrderStatus.ACCEPTED),
        ((OrderStatus.REJECTED,), OrderStatus.ACCEPTED),
        ((OrderStatus.ACCEPTED, OrderStatus.EXPIRED), OrderStatus.CANCELLED),
    ],
)
def test_should_refuse_transition_when_it_is_not_in_the_table(
    path: tuple[OrderStatus, ...], target: OrderStatus
) -> None:
    order = _submitted()
    for status in path:
        order = order.transition_to(status)

    with pytest.raises(InvalidTradingObjectError, match=f"{order.status}.*{target}"):
        order.transition_to(target)


def test_should_refuse_cancel_when_order_is_filled() -> None:
    filled = _accepted().apply_fill(_fill(quantity=100))

    with pytest.raises(InvalidTradingObjectError, match="FILLED"):
        filled.transition_to(OrderStatus.CANCELLED)


def test_should_leave_original_unchanged_when_transitioning() -> None:
    submitted = _submitted()

    submitted.transition_to(OrderStatus.ACCEPTED)

    assert submitted.status is OrderStatus.SUBMIT_PENDING


def test_should_cancel_partially_filled_order_keeping_its_fills() -> None:
    cancelled = _accepted().apply_fill(_fill()).transition_to(OrderStatus.CANCELLED)

    assert cancelled.status is OrderStatus.CANCELLED
    assert cancelled.filled_quantity == 40
    assert cancelled.is_terminal


# --- Fills --------------------------------------------------------------------------------


def test_should_complete_order_when_two_partial_fills_add_up() -> None:
    partial = _accepted().apply_fill(_fill("f1", 40, "5.25"))
    filled = partial.apply_fill(_fill("f2", 60, "5.26"))

    assert partial.status is OrderStatus.PARTIALLY_FILLED
    assert partial.remaining_quantity == 60
    assert filled.status is OrderStatus.FILLED
    assert filled.filled_quantity == 100
    assert filled.filled_notional == Decimal("525.60")
    assert filled.average_fill_price == Decimal("5.256")
    assert filled.total_commission == Decimal("0.70")
    assert filled.fills == (_fill("f1", 40, "5.25"), _fill("f2", 60, "5.26"))


def test_should_accept_sub_penny_fill_price() -> None:
    filled = _accepted().apply_fill(_fill(quantity=100, price="5.6527"))

    assert filled.average_fill_price == Decimal("5.6527")


def test_should_refuse_fill_when_it_exceeds_remaining_quantity() -> None:
    partial = _accepted().apply_fill(_fill("f1", 40))

    with pytest.raises(InvalidTradingObjectError, match="remaining"):
        partial.apply_fill(_fill("f2", 61))
    assert partial.filled_quantity == 40


@pytest.mark.parametrize(
    "overrides",
    [{"client_order_id": "run1-0002"}, {"symbol": "ABCD"}, {"side": Side.SELL}],
    ids=["other-order", "other-symbol", "other-side"],
)
def test_should_refuse_fill_when_it_does_not_match_the_order(overrides: dict[str, object]) -> None:
    fill = replace(_fill(), **overrides)  # type: ignore[arg-type]

    with pytest.raises(InvalidTradingObjectError, match="does not match"):
        _accepted().apply_fill(fill)


def test_should_refuse_fill_when_its_id_was_already_applied() -> None:
    partial = _accepted().apply_fill(_fill("f1", 40))

    with pytest.raises(InvalidTradingObjectError, match="f1"):
        partial.apply_fill(_fill("f1", 10))


@pytest.mark.parametrize(
    "path",
    [
        (OrderStatus.ACCEPTED, OrderStatus.CANCELLED),
        (OrderStatus.ACCEPTED, OrderStatus.EXPIRED),
        (OrderStatus.REJECTED,),
        (),
    ],
    ids=["cancelled", "expired", "rejected", "submit-pending"],
)
def test_should_refuse_fill_when_order_cannot_receive_fills(path: tuple[OrderStatus, ...]) -> None:
    order = _submitted()
    for status in path:
        order = order.transition_to(status)

    with pytest.raises(InvalidTradingObjectError, match="cannot receive fills"):
        order.apply_fill(_fill())


@pytest.mark.parametrize(
    ("quantity", "expected"), [(40, OrderStatus.PARTIALLY_FILLED), (100, OrderStatus.FILLED)]
)
def test_should_fill_unknown_order_when_fill_is_valid(quantity: int, expected: OrderStatus) -> None:
    unknown = _submitted().transition_to(OrderStatus.UNKNOWN)

    assert unknown.apply_fill(_fill(quantity=quantity)).status is expected


def test_should_refuse_fill_when_it_is_before_submission() -> None:
    with pytest.raises(InvalidTradingObjectError, match="before"):
        _accepted().apply_fill(_fill(filled_at=SUBMITTED_AT - timedelta(milliseconds=1)))


@pytest.mark.parametrize(
    "overrides",
    [
        {"quantity": 0},
        {"quantity": True},
        {"price": Decimal("0")},
        {"price": 5.25},
        {"commission": Decimal("-0.01")},
        {"commission": Decimal("NaN")},
        {"filled_at": datetime(2026, 12, 18, 14, 46)},
        {"fill_id": ""},
    ],
    ids=[
        "zero-qty",
        "bool-qty",
        "zero-price",
        "float-price",
        "negative-fee",
        "nan-fee",
        "naive",
        "no-id",
    ],
)
def test_should_reject_fill_when_it_violates_its_contract(overrides: dict[str, object]) -> None:
    valid = _fill()

    with pytest.raises(InvalidTradingObjectError):
        replace(valid, **overrides)  # type: ignore[arg-type]


def test_should_have_no_average_price_when_nothing_is_filled() -> None:
    order = _accepted()

    assert order.average_fill_price is None
    assert order.filled_notional == Decimal(0)


def test_should_keep_the_origin_when_order_is_submitted() -> None:
    order = _submitted()

    assert order.origin == Origin.strategy("first-pullback", "0.1.0", signal_id="sig-0001")


# --- Invariants hold for any construction path (verify finding) -------------------------------


def test_should_keep_the_decision_when_order_is_submitted() -> None:
    assert _submitted(authorised=60).decision == _allow(60)


@pytest.mark.parametrize(
    "overrides",
    [
        {"status": OrderStatus.FILLED},
        {"status": OrderStatus.PARTIALLY_FILLED},
        {"submitted_at": datetime(2026, 12, 18, 14, 46)},
        {"submitted_at": DECIDED_AT - timedelta(seconds=1)},
        {"status": "ACCEPTED"},
    ],
    ids=[
        "filled-without-fills",
        "partial-without-fills",
        "naive-time",
        "before-decision",
        "text-status",
    ],
)
def test_should_reject_direct_construction_when_state_is_inconsistent(
    overrides: dict[str, object],
) -> None:
    with pytest.raises(InvalidTradingObjectError):
        replace(_submitted(), **overrides)  # type: ignore[arg-type]


def test_should_reject_direct_construction_when_decision_is_reject() -> None:
    reject = RiskDecision(
        client_order_id="run1-0001",
        decided_at=DECIDED_AT,
        decision=Decision.REJECT,
        requested_quantity=100,
        authorised_quantity=0,
        reasons=("over budget",),
    )

    with pytest.raises(InvalidTradingObjectError, match="REJECT"):
        replace(_submitted(), decision=reject)


def test_should_reject_direct_construction_when_fills_contradict_the_status() -> None:
    partial = _accepted().apply_fill(_fill("f1", 40))

    with pytest.raises(InvalidTradingObjectError):
        replace(partial, status=OrderStatus.FILLED)
    with pytest.raises(InvalidTradingObjectError):
        replace(partial, status=OrderStatus.ACCEPTED)
    with pytest.raises(InvalidTradingObjectError):
        replace(partial, fills=(*partial.fills, _fill("f2", 61)))
    with pytest.raises(InvalidTradingObjectError):
        replace(partial, fills=(*partial.fills, _fill("f1", 10)))
