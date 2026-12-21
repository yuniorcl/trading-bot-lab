from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from trading_bot_lab.engine.clock import ClockError, VirtualClock

T1430 = datetime(2026, 12, 18, 14, 30, tzinfo=UTC)


def test_should_advance_when_target_is_later() -> None:
    clock = VirtualClock(T1430)

    clock.advance_to(T1430 + timedelta(minutes=1))

    assert clock.now() == T1430 + timedelta(minutes=1)


def test_should_stay_when_target_is_the_same_instant() -> None:
    clock = VirtualClock(T1430)

    clock.advance_to(T1430)

    assert clock.now() == T1430


def test_should_refuse_going_back_in_time() -> None:
    clock = VirtualClock(T1430 + timedelta(minutes=1))

    with pytest.raises(ClockError, match="backwards"):
        clock.advance_to(T1430)
    assert clock.now() == T1430 + timedelta(minutes=1)


@pytest.mark.parametrize(
    "instant",
    [
        datetime(2026, 12, 18, 14, 30),
        datetime(2026, 12, 18, 9, 30, tzinfo=ZoneInfo("America/New_York")),
    ],
    ids=["naive", "new-york"],
)
def test_should_refuse_instant_when_not_utc(instant: datetime) -> None:
    with pytest.raises(ClockError, match="UTC"):
        VirtualClock(instant)
    clock = VirtualClock(T1430)
    with pytest.raises(ClockError, match="UTC"):
        clock.advance_to(instant)
