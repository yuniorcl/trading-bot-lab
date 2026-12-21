"""Virtual UTC clock for simulation: it only moves forward (D7)."""

from datetime import UTC, datetime


class ClockError(ValueError):
    """An instant is not UTC, or would move simulated time backwards."""


def require_utc_instant(name: str, value: object) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.tzinfo != UTC:
        raise ClockError(f"{name} must be a UTC datetime, got {value!r}")
    return value


class VirtualClock:
    def __init__(self, start: datetime) -> None:
        self._now = require_utc_instant("start", start)

    def now(self) -> datetime:
        return self._now

    def advance_to(self, instant: datetime) -> None:
        require_utc_instant("instant", instant)
        if instant < self._now:
            raise ClockError(
                f"cannot move backwards from {self._now.isoformat()} to {instant.isoformat()}"
            )
        self._now = instant
