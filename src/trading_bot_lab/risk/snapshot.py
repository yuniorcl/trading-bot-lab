"""Risk's read model of the account (D1). The ledger builds it; it validates itself."""

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from trading_bot_lab.domain.market_bar import SYMBOL_PATTERN
from trading_bot_lab.domain.trading import Direction


class InvalidSnapshotError(ValueError):
    """The account snapshot is inconsistent. Risk refuses to decide on it."""


@dataclass(frozen=True, slots=True)
class OpenPosition:
    symbol: str
    direction: Direction
    quantity: int
    average_entry: Decimal
    stop: Decimal
    mark: Decimal

    def __post_init__(self) -> None:
        _require_symbol(self.symbol)
        _require_direction(self.direction)
        _require_quantity(self.quantity)
        for name in ("average_entry", "stop", "mark"):
            _require_positive(name, getattr(self, name))
        # No side check against the entry: a stop moved to breakeven or beyond is legitimate
        # and commits no loss; a mark beyond the stop is a gap. Both are handled by daily_loss.


@dataclass(frozen=True, slots=True)
class PendingEntry:
    symbol: str
    direction: Direction
    quantity: int
    entry_price: Decimal
    reserved_risk: Decimal

    def __post_init__(self) -> None:
        _require_symbol(self.symbol)
        _require_direction(self.direction)
        _require_quantity(self.quantity)
        _require_positive("entry_price", self.entry_price)
        _require_finite("reserved_risk", self.reserved_risk)
        if self.reserved_risk < 0:
            raise InvalidSnapshotError(f"{self.symbol}: reserved_risk must not be negative")


@dataclass(frozen=True, slots=True)
class PendingClose:
    symbol: str
    quantity: int

    def __post_init__(self) -> None:
        _require_symbol(self.symbol)
        _require_quantity(self.quantity)


@dataclass(frozen=True, slots=True)
class RiskSnapshot:
    equity: Decimal
    session_day: date
    realized_net_today: Decimal
    open_positions: tuple[OpenPosition, ...]
    pending_entries: tuple[PendingEntry, ...]
    pending_closes: tuple[PendingClose, ...]
    daily_loss_latched: bool
    unknown_order_state: bool
    data_stale: bool

    def __post_init__(self) -> None:
        _require_positive("equity", self.equity)
        _require_finite("realized_net_today", self.realized_net_today)
        if isinstance(self.session_day, datetime) or not isinstance(self.session_day, date):
            raise InvalidSnapshotError(f"session_day must be a date, got {self.session_day!r}")
        for name in ("daily_loss_latched", "unknown_order_state", "data_stale"):
            if not isinstance(getattr(self, name), bool):
                raise InvalidSnapshotError(f"{name} must be a bool")
        for name, kind in (
            ("open_positions", OpenPosition),
            ("pending_entries", PendingEntry),
            ("pending_closes", PendingClose),
        ):
            rows = getattr(self, name)
            if not isinstance(rows, tuple) or not all(isinstance(row, kind) for row in rows):
                raise InvalidSnapshotError(f"{name} must be a tuple of {kind.__name__}")
        for name, rows in (
            ("open_positions", self.open_positions),
            ("pending_entries", self.pending_entries),
        ):
            repeated = [
                symbol for symbol, times in Counter(row.symbol for row in rows).items() if times > 1
            ]
            if repeated:
                raise InvalidSnapshotError(f"one row per symbol in {name}: {repeated}")
        # A partially filled entry is both an open position and a pending entry (same direction).
        for entry in self.pending_entries:
            position = self.position(entry.symbol)
            if position is not None and position.direction is not entry.direction:
                raise InvalidSnapshotError(
                    f"{entry.symbol}: pending {entry.direction} entry against an open "
                    f"{position.direction} position"
                )
        for symbol, closing in self._pending_close_quantities().items():
            position = self.position(symbol)
            if position is None or closing > position.quantity:
                raise InvalidSnapshotError(
                    f"{symbol}: pending close of {closing} exceeds the open quantity"
                )

    @property
    def symbols_in_use(self) -> frozenset[str]:
        return frozenset(self._entry_symbols())

    def _entry_symbols(self) -> list[str]:  # symbols may repeat across both collections
        return [row.symbol for row in self.open_positions] + [
            row.symbol for row in self.pending_entries
        ]

    def position(self, symbol: str) -> OpenPosition | None:
        return next((row for row in self.open_positions if row.symbol == symbol), None)

    def pending_close_quantity(self, symbol: str) -> int:
        return self._pending_close_quantities().get(symbol, 0)

    def _pending_close_quantities(self) -> dict[str, int]:
        totals: dict[str, int] = {}
        for row in self.pending_closes:
            totals[row.symbol] = totals.get(row.symbol, 0) + row.quantity
        return totals


def _require_symbol(symbol: object) -> None:
    if not isinstance(symbol, str) or not SYMBOL_PATTERN.fullmatch(symbol):
        raise InvalidSnapshotError(f"invalid symbol {symbol!r}")


def _require_direction(direction: object) -> None:
    if not isinstance(direction, Direction):
        raise InvalidSnapshotError(f"direction must be a Direction, got {direction!r}")


def _require_quantity(quantity: object) -> None:
    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
        raise InvalidSnapshotError(f"quantity must be a positive int, got {quantity!r}")


def _require_finite(name: str, value: object) -> None:
    if not isinstance(value, Decimal) or not value.is_finite():
        raise InvalidSnapshotError(f"{name} must be a finite Decimal, got {value!r}")


def _require_positive(name: str, value: object) -> None:
    _require_finite(name, value)
    if not isinstance(value, Decimal) or value <= 0:
        raise InvalidSnapshotError(f"{name} must be positive, got {value}")
