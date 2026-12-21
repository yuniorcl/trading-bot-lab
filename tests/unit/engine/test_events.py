from datetime import UTC, datetime, timedelta

import pytest

from trading_bot_lab.engine.clock import ClockError, VirtualClock
from trading_bot_lab.engine.events import EventQueue

T1430 = datetime(2026, 12, 18, 14, 30, tzinfo=UTC)


def _at(minute: int) -> datetime:
    return T1430 + timedelta(minutes=minute)


def _queue() -> tuple[VirtualClock, EventQueue[str]]:
    clock = VirtualClock(T1430)
    return clock, EventQueue(clock)


def _drain(clock: VirtualClock, queue: EventQueue[str]) -> list[tuple[str, datetime]]:
    delivered = []
    while queue:
        event = queue.pop()
        delivered.append((event.payload, clock.now()))
    return delivered


def test_should_deliver_by_time_with_ties_in_scheduling_order() -> None:
    clock, queue = _queue()
    queue.schedule(_at(2), "A")
    queue.schedule(_at(1), "B")
    queue.schedule(_at(1), "C")

    assert _drain(clock, queue) == [("B", _at(1)), ("C", _at(1)), ("A", _at(2))]


def test_should_expose_the_event_instant_when_delivered() -> None:
    _, queue = _queue()
    queue.schedule(_at(1), "A")

    event = queue.pop()

    assert (event.at, event.payload) == (_at(1), "A")


def test_should_refuse_event_when_scheduled_in_the_past() -> None:
    clock, queue = _queue()
    clock.advance_to(_at(2))

    with pytest.raises(ClockError, match="past"):
        queue.schedule(_at(1), "late")
    assert len(queue) == 0


def test_should_accept_event_at_the_current_instant() -> None:
    clock, queue = _queue()
    clock.advance_to(_at(2))

    queue.schedule(_at(2), "now")

    assert _drain(clock, queue) == [("now", _at(2))]


def test_should_place_events_scheduled_during_processing_in_order() -> None:
    clock, queue = _queue()
    queue.schedule(_at(1), "first")
    queue.schedule(_at(2), "pending")

    assert queue.pop().payload == "first"
    queue.schedule(_at(1), "same-instant")
    queue.schedule(_at(3), "later")

    assert _drain(clock, queue) == [
        ("same-instant", _at(1)),
        ("pending", _at(2)),
        ("later", _at(3)),
    ]


def test_should_deliver_the_same_order_when_input_is_the_same() -> None:
    schedule = [(_at(m), f"e{i}") for i, m in enumerate([3, 1, 2, 1, 3, 0, 2])]
    runs = []
    for _ in range(2):
        clock, queue = _queue()
        for at, payload in schedule:
            queue.schedule(at, payload)
        runs.append(_drain(clock, queue))

    assert runs[0] == runs[1]
    assert [payload for payload, _ in runs[0]] == ["e5", "e1", "e3", "e2", "e6", "e0", "e4"]


def test_should_fail_when_popping_an_empty_queue() -> None:
    _, queue = _queue()

    with pytest.raises(IndexError):
        queue.pop()


def test_should_refuse_event_when_instant_is_not_utc() -> None:
    _, queue = _queue()

    with pytest.raises(ClockError, match="UTC"):
        queue.schedule(datetime(2026, 12, 18, 14, 31), "naive")
