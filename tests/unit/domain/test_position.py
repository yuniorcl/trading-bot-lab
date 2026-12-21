from decimal import Decimal

import pytest

from trading_bot_lab.domain.position import Lot, Position, PositionError
from trading_bot_lab.domain.trading import Direction


def _long(*lots: tuple[int, str]) -> Position:
    position = Position.flat("CSBR", Direction.LONG)
    for quantity, price in lots:
        position = position.add(Direction.LONG, quantity, Decimal(price))
    return position


def test_should_sum_lots_when_two_entry_fills_arrive() -> None:
    position = _long((40, "5.25"), (8, "5.26"))

    assert position.quantity == 48
    assert position.cost_basis == Decimal("252.08")
    assert position.unrealized(Decimal("5.30")) == Decimal("2.32")
    assert position.average_entry == Decimal("252.08") / 48
    assert position.lots == (Lot(40, Decimal("5.25")), Lot(8, Decimal("5.26")))


def test_should_consume_lots_fifo_when_closing_part() -> None:
    position, realized = _long((40, "5.25"), (8, "5.26")).reduce(44, Decimal("5.50"))

    assert realized == Decimal("10.96")
    assert position.lots == (Lot(4, Decimal("5.26")),)


def test_should_realize_a_short_loss_when_bought_back_higher() -> None:
    short = Position.flat("ABCD", Direction.SHORT).add(Direction.SHORT, 50, Decimal("4.00"))

    flat, realized = short.reduce(50, Decimal("4.10"))

    assert realized == Decimal("-5.00")
    assert flat.quantity == 0
    assert flat.is_flat


def test_should_measure_short_unrealized_from_the_mark() -> None:
    short = Position.flat("ABCD", Direction.SHORT).add(Direction.SHORT, 50, Decimal("4.00"))

    assert short.unrealized(Decimal("3.90")) == Decimal("5.00")


def test_should_refuse_a_reduction_that_crosses_zero() -> None:
    position = _long((48, "5.25"))

    with pytest.raises(PositionError, match="exceeds"):
        position.reduce(49, Decimal("5.50"))
    assert position.quantity == 48


def test_should_refuse_a_lot_in_the_opposite_direction() -> None:
    with pytest.raises(PositionError, match="direction"):
        _long((48, "5.25")).add(Direction.SHORT, 10, Decimal("5.30"))


@pytest.mark.parametrize(
    ("quantity", "price"),
    [
        (0, Decimal("5.25")),
        (-1, Decimal("5.25")),
        (True, Decimal("5.25")),
        (10, Decimal(0)),
        (10, 5.25),
    ],
    ids=["zero", "negative", "bool", "zero-price", "float-price"],
)
def test_should_refuse_an_invalid_lot(quantity: object, price: object) -> None:
    with pytest.raises(PositionError):
        Position.flat("CSBR", Direction.LONG).add(Direction.LONG, quantity, price)  # type: ignore[arg-type]


def test_should_refuse_reducing_a_flat_position() -> None:
    with pytest.raises(PositionError):
        Position.flat("CSBR", Direction.LONG).reduce(1, Decimal("5.00"))


def test_should_have_no_average_when_flat() -> None:
    flat = Position.flat("CSBR", Direction.LONG)

    assert flat.average_entry is None
    assert flat.unrealized(Decimal("5.00")) == Decimal(0)


def test_should_refuse_an_invalid_symbol_or_direction() -> None:
    with pytest.raises(PositionError):
        Position.flat("csbr", Direction.LONG)
    with pytest.raises(PositionError):
        Position.flat("CSBR", "LONG")  # type: ignore[arg-type]
