"""Market bar contract: an immutable OHLCV interval that is valid by construction."""

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from enum import StrEnum

_SYMBOL_PATTERN = re.compile(r"[A-Z0-9][A-Z0-9.\-]*")


class InvalidBarError(ValueError):
    """A bar violates the contract. Never corrected silently."""


class Timeframe(StrEnum):
    ONE_MINUTE = "1m"
    FIVE_MINUTES = "5m"

    @property
    def minutes(self) -> int:
        return {Timeframe.ONE_MINUTE: 1, Timeframe.FIVE_MINUTES: 5}[self]

    @property
    def duration(self) -> timedelta:
        return timedelta(minutes=self.minutes)


@dataclass(frozen=True, slots=True)
class MarketBar:
    """OHLCV for [open_at, close_at), first known to the lab at available_at.

    All timestamps are UTC. Prices are Decimal; volume is an integer share count.
    """

    symbol: str
    timeframe: Timeframe
    open_at: datetime
    close_at: datetime
    available_at: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int
    feed: str

    def __post_init__(self) -> None:
        self._check_identity()
        self._check_timestamps()
        self._check_prices()
        self._check_volume()

    def is_available_at(self, as_of: datetime) -> bool:
        """True only once the lab could have known this bar. The single lookahead guard."""
        _require_utc("as_of", as_of)
        return self.available_at <= as_of

    def _check_identity(self) -> None:
        if not _SYMBOL_PATTERN.fullmatch(self.symbol):
            raise InvalidBarError(f"symbol {self.symbol!r} must be upper case A-Z, 0-9, '.' or '-'")
        if not self.feed:
            raise InvalidBarError("feed must not be empty")

    def _check_timestamps(self) -> None:
        if not isinstance(self.timeframe, Timeframe):
            raise InvalidBarError(f"timeframe must be a Timeframe, got {self.timeframe!r}")
        for name in ("open_at", "close_at", "available_at"):
            _require_utc(name, getattr(self, name))
        if self.close_at - self.open_at != self.timeframe.duration:
            raise InvalidBarError(
                f"close_at must be open_at + {self.timeframe.value} "
                f"(got {self.open_at.isoformat()} -> {self.close_at.isoformat()})"
            )
        if (
            self.open_at.second
            or self.open_at.microsecond
            or self.open_at.minute % self.timeframe.minutes
        ):
            raise InvalidBarError(
                f"open_at {self.open_at.isoformat()} is not aligned to {self.timeframe.value}"
            )
        if self.available_at < self.close_at:
            raise InvalidBarError("available_at must not be earlier than close_at")

    def _check_prices(self) -> None:
        for name in ("open", "high", "low", "close"):
            value = getattr(self, name)
            if not isinstance(value, Decimal) or not value.is_finite():
                raise InvalidBarError(f"{name} must be a finite Decimal, got {value!r}")
            if value <= 0:
                raise InvalidBarError(f"{name} must be positive, got {value}")
        if not (
            self.low <= min(self.open, self.close)
            and self.high >= max(self.open, self.close)
            and self.low <= self.high
        ):
            raise InvalidBarError(
                f"OHLC inconsistent: O={self.open} H={self.high} L={self.low} C={self.close}"
            )

    def _check_volume(self) -> None:
        if isinstance(self.volume, bool) or not isinstance(self.volume, int):
            raise InvalidBarError(f"volume must be an int, got {self.volume!r}")
        if self.volume < 0:
            raise InvalidBarError(f"volume must not be negative, got {self.volume}")


def _require_utc(name: str, value: datetime) -> None:
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise InvalidBarError(f"{name} must be a timezone-aware datetime")
    if value.tzinfo != UTC:
        raise InvalidBarError(f"{name} must be in UTC, got {value.tzinfo}")
