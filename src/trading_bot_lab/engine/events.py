"""Deterministic event queue: by instant, ties in scheduling order; delivery advances the
clock. No seed and no priority by event kind (D7)."""

import heapq
from dataclasses import dataclass, field
from datetime import datetime
from itertools import count

from trading_bot_lab.engine.clock import ClockError, VirtualClock, require_utc_instant


@dataclass(frozen=True, slots=True, order=True)
class ScheduledEvent[T]:
    at: datetime
    sequence: int
    payload: T = field(compare=False)


class EventQueue[T]:
    def __init__(self, clock: VirtualClock) -> None:
        self._clock = clock
        self._heap: list[ScheduledEvent[T]] = []
        self._sequence = count()

    def __len__(self) -> int:
        return len(self._heap)

    def schedule(self, at: datetime, payload: T) -> None:
        require_utc_instant("at", at)
        if at < self._clock.now():
            raise ClockError(
                f"cannot schedule an event in the past ({at.isoformat()} < "
                f"{self._clock.now().isoformat()})"
            )
        heapq.heappush(self._heap, ScheduledEvent(at, next(self._sequence), payload))

    def pop(self) -> ScheduledEvent[T]:
        """Earliest event; the clock moves to its instant. IndexError when empty."""
        event = heapq.heappop(self._heap)
        self._clock.advance_to(event.at)
        return event
