"""A position as FIFO lots, so realized P&L is exact in Decimal (D1, D2)."""

from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Self

from trading_bot_lab.domain.market_bar import SYMBOL_PATTERN
from trading_bot_lab.domain.trading import Direction

ZERO = Decimal(0)


class PositionError(ValueError):
    """A lot or reduction would make the position inconsistent (for example cross zero)."""


@dataclass(frozen=True, slots=True)
class Lot:
    quantity: int
    price: Decimal

    def __post_init__(self) -> None:
        if (
            isinstance(self.quantity, bool)
            or not isinstance(self.quantity, int)
            or self.quantity <= 0
        ):
            raise PositionError(f"lot quantity must be a positive int, got {self.quantity!r}")
        if not isinstance(self.price, Decimal) or not self.price.is_finite() or self.price <= 0:
            raise PositionError(f"lot price must be a positive finite Decimal, got {self.price!r}")


@dataclass(frozen=True, slots=True)
class Position:
    symbol: str
    direction: Direction
    lots: tuple[Lot, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.symbol, str) or not SYMBOL_PATTERN.fullmatch(self.symbol):
            raise PositionError(f"invalid symbol {self.symbol!r}")
        if not isinstance(self.direction, Direction):
            raise PositionError(f"direction must be a Direction, got {self.direction!r}")

    @classmethod
    def flat(cls, symbol: str, direction: Direction) -> Self:
        return cls(symbol, direction)

    @property
    def quantity(self) -> int:
        return sum(lot.quantity for lot in self.lots)

    @property
    def is_flat(self) -> bool:
        return not self.lots

    @property
    def cost_basis(self) -> Decimal:
        return sum((lot.price * lot.quantity for lot in self.lots), ZERO)

    @property
    def average_entry(self) -> Decimal | None:
        """For display and the risk snapshot only; never used to compute P&L."""
        return self.cost_basis / self.quantity if self.lots else None

    def unrealized(self, mark: Decimal) -> Decimal:
        value = mark * self.quantity
        return (
            value - self.cost_basis if self.direction is Direction.LONG else self.cost_basis - value
        )

    def add(self, direction: Direction, quantity: int, price: Decimal) -> Self:
        if direction is not self.direction:
            raise PositionError(
                f"{self.symbol}: cannot add a {direction} lot to a {self.direction} position "
                "(opposite direction; reversals are refused)"
            )
        return replace(self, lots=(*self.lots, Lot(quantity, price)))

    def reduce(self, quantity: int, price: Decimal) -> tuple[Self, Decimal]:
        """Consume lots oldest first; return the new position and the realized gross P&L."""
        exit_lot = Lot(quantity, price)  # validates quantity and price
        if quantity > self.quantity:
            raise PositionError(
                f"{self.symbol}: reduction of {quantity} exceeds the open quantity {self.quantity}"
            )
        remaining = quantity
        realized = ZERO
        lots: list[Lot] = []
        for lot in self.lots:
            taken = min(lot.quantity, remaining)
            remaining -= taken
            move = exit_lot.price - lot.price
            if self.direction is Direction.SHORT:
                move = -move
            realized += move * taken
            if lot.quantity > taken:
                lots.append(Lot(lot.quantity - taken, lot.price))
        return replace(self, lots=tuple(lots)), realized
