"""Trading intents: what a strategy wants (Signal), what it asks for (OrderIntent) and
what risk authorises (RiskDecision). Each is valid by construction."""

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from enum import StrEnum
from typing import Self

from trading_bot_lab.domain.market_bar import SYMBOL_PATTERN

IDENTIFIER_PATTERN = re.compile(r"[A-Za-z0-9._-]{1,64}")
PENNY = Decimal("0.01")
SUB_PENNY = Decimal("0.0001")
ONE_DOLLAR = Decimal("1")


class InvalidTradingObjectError(ValueError):
    """A signal, intent, decision, order or fill violates its contract."""


class Direction(StrEnum):
    LONG = "LONG"
    SHORT = "SHORT"


class Side(StrEnum):
    BUY = "BUY"
    SELL = "SELL"


class Purpose(StrEnum):
    OPEN = "OPEN"
    CLOSE = "CLOSE"


class OrderType(StrEnum):
    MARKET = "MARKET"
    LIMIT = "LIMIT"
    STOP = "STOP"
    STOP_LIMIT = "STOP_LIMIT"

    @property
    def needs_limit_price(self) -> bool:
        return self in (OrderType.LIMIT, OrderType.STOP_LIMIT)

    @property
    def needs_stop_price(self) -> bool:
        return self in (OrderType.STOP, OrderType.STOP_LIMIT)


class TimeInForce(StrEnum):
    DAY = "DAY"


class Decision(StrEnum):
    ALLOW = "ALLOW"
    REJECT = "REJECT"


class OriginKind(StrEnum):
    STRATEGY = "STRATEGY"
    MANUAL = "MANUAL"


@dataclass(frozen=True, slots=True)
class Signal:
    """A strategy decision taken at `decision_at` using only data known at `data_as_of`."""

    signal_id: str
    strategy_id: str
    strategy_version: str
    symbol: str
    direction: Direction
    decision_at: datetime
    data_as_of: datetime
    evidence: tuple[tuple[str, str], ...]

    def __post_init__(self) -> None:
        require_identifier("signal_id", self.signal_id)
        if not self.strategy_id or not self.strategy_version:
            raise InvalidTradingObjectError("strategy_id and strategy_version must not be empty")
        require_symbol(self.symbol)
        require_enum("direction", self.direction, Direction)
        _require_evidence(self.evidence)
        require_utc("decision_at", self.decision_at)
        require_utc("data_as_of", self.data_as_of)
        if self.data_as_of > self.decision_at:
            raise InvalidTradingObjectError(
                f"lookahead: data_as_of {self.data_as_of.isoformat()} is after "
                f"decision_at {self.decision_at.isoformat()}"
            )


@dataclass(frozen=True, slots=True)
class Origin:
    """Who asked for an intent: a strategy (id, version and, for entries, its signal) or
    the operator by hand. Gives the trace signal -> intent -> order (NFR03)."""

    kind: OriginKind
    strategy_id: str | None
    strategy_version: str | None
    signal_id: str | None

    @classmethod
    def strategy(
        cls, strategy_id: str, strategy_version: str, signal_id: str | None = None
    ) -> Self:
        return cls(OriginKind.STRATEGY, strategy_id, strategy_version, signal_id)

    @classmethod
    def from_signal(cls, signal: Signal) -> Self:
        return cls.strategy(signal.strategy_id, signal.strategy_version, signal.signal_id)

    @classmethod
    def manual(cls) -> Self:
        return cls(OriginKind.MANUAL, None, None, None)

    def __post_init__(self) -> None:
        require_enum("kind", self.kind, OriginKind)
        if self.kind is OriginKind.STRATEGY:
            if not self.strategy_id or not self.strategy_version:
                raise InvalidTradingObjectError(
                    "a STRATEGY origin requires strategy_id and strategy_version"
                )
            if self.signal_id is not None:
                require_identifier("signal_id", self.signal_id)
        elif (self.strategy_id, self.strategy_version, self.signal_id) != (None, None, None):
            raise InvalidTradingObjectError(
                "a MANUAL origin must not have strategy_id, strategy_version or signal_id"
            )


@dataclass(frozen=True, slots=True)
class OrderIntent:
    """An order the lab wants to place. Side + purpose give the position direction (D1)."""

    client_order_id: str
    symbol: str
    side: Side
    purpose: Purpose
    quantity: int
    order_type: OrderType
    limit_price: Decimal | None
    stop_price: Decimal | None
    stop_loss: Decimal | None
    origin: Origin
    time_in_force: TimeInForce = TimeInForce.DAY

    def __post_init__(self) -> None:
        require_client_order_id(self.client_order_id)
        if not isinstance(self.origin, Origin):
            raise InvalidTradingObjectError(f"origin must be an Origin, got {self.origin!r}")
        require_symbol(self.symbol)
        require_enum("side", self.side, Side)
        require_enum("purpose", self.purpose, Purpose)
        require_enum("order_type", self.order_type, OrderType)
        require_enum("time_in_force", self.time_in_force, TimeInForce)
        require_positive_quantity("quantity", self.quantity)
        self._check_prices_match_type()
        self._check_stop_loss()
        if (
            self.purpose is Purpose.OPEN
            and self.origin.kind is OriginKind.STRATEGY
            and self.origin.signal_id is None
        ):
            raise InvalidTradingObjectError(
                "a strategy entry requires the signal_id of the signal it comes from"
            )

    @property
    def direction(self) -> Direction:
        """Direction of the position this intent opens or closes."""
        opens_long = self.side is Side.BUY
        if self.purpose is Purpose.CLOSE:
            opens_long = not opens_long
        return Direction.LONG if opens_long else Direction.SHORT

    @property
    def entry_price(self) -> Decimal | None:
        """The price an entry is expected at: the limit, else the stop; None for MARKET."""
        return self.limit_price if self.limit_price is not None else self.stop_price

    def _check_prices_match_type(self) -> None:
        for name, needed in (
            ("limit_price", self.order_type.needs_limit_price),
            ("stop_price", self.order_type.needs_stop_price),
        ):
            value: Decimal | None = getattr(self, name)
            if needed and value is None:
                raise InvalidTradingObjectError(f"{self.order_type} order requires {name}")
            if not needed and value is not None:
                raise InvalidTradingObjectError(f"{self.order_type} order must not have {name}")
            if value is not None:
                require_order_price(name, value)

    def _check_stop_loss(self) -> None:
        if self.purpose is Purpose.CLOSE:
            if self.stop_loss is not None:
                raise InvalidTradingObjectError("a CLOSE intent must not have a stop_loss")
            return
        if self.stop_loss is None:
            raise InvalidTradingObjectError("an OPEN intent requires a protective stop_loss")
        require_order_price("stop_loss", self.stop_loss)
        entry = self.entry_price
        if entry is None:
            return  # MARKET entry: checked against a reference price by risk sizing (D2)
        if self.side is Side.BUY and self.stop_loss >= entry:
            raise InvalidTradingObjectError(
                f"a long stop_loss {self.stop_loss} must be below the entry price {entry}"
            )
        if self.side is Side.SELL and self.stop_loss <= entry:
            raise InvalidTradingObjectError(
                f"a short stop_loss {self.stop_loss} must be above the entry price {entry}"
            )


@dataclass(frozen=True, slots=True)
class RiskDecision:
    """Risk's answer to one intent: ALLOW some quantity, or REJECT with reasons (D4)."""

    client_order_id: str
    decided_at: datetime
    decision: Decision
    requested_quantity: int
    authorised_quantity: int
    reasons: tuple[str, ...]

    def __post_init__(self) -> None:
        require_client_order_id(self.client_order_id)
        require_utc("decided_at", self.decided_at)
        require_enum("decision", self.decision, Decision)
        require_positive_quantity("requested_quantity", self.requested_quantity)
        if isinstance(self.authorised_quantity, bool) or not isinstance(
            self.authorised_quantity, int
        ):
            raise InvalidTradingObjectError("authorised_quantity must be an int")
        if self.decision is Decision.ALLOW:
            if not 1 <= self.authorised_quantity <= self.requested_quantity:
                raise InvalidTradingObjectError(
                    f"ALLOW authorised_quantity must be between 1 and {self.requested_quantity}, "
                    f"got {self.authorised_quantity}"
                )
        else:
            if self.authorised_quantity != 0:
                raise InvalidTradingObjectError("REJECT authorised_quantity must be 0")
            if not self.reasons or not all(self.reasons):
                raise InvalidTradingObjectError("REJECT requires at least one non-empty reason")

    @property
    def is_allowed(self) -> bool:
        return self.decision is Decision.ALLOW


def _require_evidence(evidence: object) -> None:
    pairs_ok = isinstance(evidence, tuple) and all(
        isinstance(pair, tuple)
        and len(pair) == 2
        and all(isinstance(part, str) for part in pair)
        and pair[0]
        for pair in evidence
    )
    if not pairs_ok:
        raise InvalidTradingObjectError(
            "evidence must be a tuple of (key, value) text pairs with non-empty keys, "
            f"got {evidence!r}"
        )


# --- Shared contract checks (also used by orders) --------------------------------------------


def require_utc(name: str, value: object) -> None:
    if not isinstance(value, datetime) or value.tzinfo is None or value.tzinfo != UTC:
        raise InvalidTradingObjectError(f"{name} must be a UTC datetime, got {value!r}")


def require_symbol(symbol: object) -> None:
    if not isinstance(symbol, str) or not SYMBOL_PATTERN.fullmatch(symbol):
        raise InvalidTradingObjectError(
            f"symbol {symbol!r} must be upper case A-Z, 0-9, '.' or '-'"
        )


def require_identifier(name: str, value: object) -> None:
    if not isinstance(value, str) or not IDENTIFIER_PATTERN.fullmatch(value):
        raise InvalidTradingObjectError(
            f"{name} {value!r} must be 1-64 characters from [A-Za-z0-9._-]"
        )


def require_client_order_id(value: object) -> None:
    require_identifier("client_order_id", value)


def require_enum(name: str, value: object, enum: type[StrEnum]) -> None:
    if not isinstance(value, enum):
        raise InvalidTradingObjectError(f"{name} must be a {enum.__name__}, got {value!r}")


def require_positive_quantity(name: str, value: object) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise InvalidTradingObjectError(f"{name} must be a positive whole number, got {value!r}")


def require_positive_price(name: str, value: object) -> Decimal:
    if not isinstance(value, Decimal) or not value.is_finite():
        raise InvalidTradingObjectError(f"{name} must be a finite Decimal, got {value!r}")
    if value <= 0:
        raise InvalidTradingObjectError(f"{name} must be positive, got {value}")
    return value


def round_up_to_increment(price: Decimal) -> Decimal:
    """The lowest valid order price at or above `price`: $0.01 from $1.00, $0.0001 below.

    Raw prints can be sub-penny; a protective stop for a short is rounded up, never down."""
    below_dollar = price.quantize(SUB_PENNY, rounding=ROUND_CEILING)
    if below_dollar < ONE_DOLLAR:
        return below_dollar
    return price.quantize(PENNY, rounding=ROUND_CEILING)


def round_down_to_increment(price: Decimal) -> Decimal:
    """The highest valid order price at or below `price`: $0.01 from $1.00, $0.0001 below."""
    on_cent = price.quantize(PENNY, rounding=ROUND_FLOOR)
    if on_cent >= ONE_DOLLAR:
        return on_cent
    return price.quantize(SUB_PENNY, rounding=ROUND_FLOOR)


def require_order_price(name: str, value: object) -> None:
    """Positive and on the US minimum increment: $0.01 from $1.00, $0.0001 below (D3)."""
    price = require_positive_price(name, value)
    increment = PENNY if price >= ONE_DOLLAR else SUB_PENNY
    if price % increment != 0:
        raise InvalidTradingObjectError(
            f"{name} {price} is not a multiple of the minimum price increment {increment}"
        )
