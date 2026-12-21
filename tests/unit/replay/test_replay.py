from datetime import UTC, datetime

from trading_bot_lab.backtest.runner import run_backtest
from trading_bot_lab.backtest.session import BacktestSession
from trading_bot_lab.replay.replay import Replay
from trading_bot_lab.strategies.lower_high_short import LowerHighShort

from ..backtest.builders import WIDE_LIMITS, settings
from ..strategies.test_lower_high_short import CONFIG, PATTERN, _always, _bars

BARS = _bars([*PATTERN, ("5.45", "5.50", "5.30", "5.35"), ("5.35", "5.40", "5.20", "5.25")])


def _replay() -> Replay:
    return Replay(BARS, BacktestSession(settings(WIDE_LIMITS), LowerHighShort(CONFIG, _always)))


def test_should_show_only_processed_bars_when_stepping() -> None:
    replay = _replay()

    assert replay.step(3) == 3

    view = replay.view()
    assert view.bar == BARS[2]
    assert view.processed == 3
    assert view.total == len(BARS)
    assert all(b.available_at <= BARS[2].available_at for b in view.recent)
    assert len(view.recent) == 3


def test_should_process_bars_until_an_instant() -> None:
    replay = _replay()

    replay.until(datetime(2026, 12, 18, 14, 35, tzinfo=UTC))  # 09:35 ET

    assert replay.view().processed == 5  # bars available 09:31 ... 09:35
    assert replay.view().bar == BARS[4]


def test_should_equal_the_backtest_when_replayed_to_the_end_one_bar_at_a_time() -> None:
    replay = _replay()
    while replay.step(1):
        pass

    expected = run_backtest(BARS, LowerHighShort(CONFIG, _always), settings(WIDE_LIMITS))
    assert replay.session.result() == expected
    assert replay.view().done


def test_should_report_new_events_once() -> None:
    replay = _replay()
    replay.step(10)  # the trigger bar: one assessment
    first = replay.view()
    replay.step(1)  # the entry fills
    second = replay.view()
    third = replay.view()

    assert len(first.new_assessments) == 1
    assert first.new_fills == ()
    assert len(second.new_fills) >= 1
    # the entry filled, so its attached stop went through risk: a new, different assessment
    assert [a.decision.client_order_id for a in second.new_assessments] == ["run1-00002"]
    assert first.new_assessments[0].decision.client_order_id == "run1-00001"
    assert (third.new_assessments, third.new_fills) == ((), ())
    assert second.positions[0].direction.value == "SHORT"
