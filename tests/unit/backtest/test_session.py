from decimal import Decimal

import pytest

from trading_bot_lab.backtest.session import BacktestSession, ManualEntryError
from trading_bot_lab.domain.orders import OrderStatus
from trading_bot_lab.domain.trading import Decision, OrderType, OriginKind, Purpose, Side

from .builders import ScriptedStrategy, bar, on_minute, proposal, settings


def test_should_size_and_fill_a_manual_short_from_the_next_bar() -> None:
    session = BacktestSession(settings())
    session.process(bar(0, "5.20", "5.30", "5.10", "5.25"))

    assessment = session.submit_manual("CSBR", proposal(side=Side.SELL, stop_loss="5.50"))
    session.process(bar(1, "5.20", "5.30", "5.15", "5.22"))

    assert assessment.decision.authorised_quantity == 37
    (entry,) = [o for o in session.result().orders if o.intent.purpose is Purpose.OPEN]
    assert entry.intent.origin.kind is OriginKind.MANUAL
    assert entry.status is OrderStatus.FILLED
    (entry_fill, *_) = session.result().fills
    assert entry_fill.price == Decimal("5.18440")  # open 5.20 minus 30 bps adverse cost
    assert session.result().entries_proposed == 1


def test_should_refuse_a_manual_entry_without_a_bar_for_the_symbol() -> None:
    session = BacktestSession(settings())
    session.process(bar(0, "5.20", "5.30", "5.10", "5.25"))

    with pytest.raises(ManualEntryError, match="ABCD"):
        session.submit_manual("ABCD", proposal())

    assert session.result().orders == ()


def test_should_keep_a_rejected_manual_entry_in_the_trace() -> None:
    session = BacktestSession(settings())
    session.process(bar(0, "9.00", "9.10", "8.90", "9.00"))

    assessment = session.submit_manual("CSBR", proposal(stop_loss="8.50"))

    assert assessment.decision.decision is Decision.REJECT
    assert session.result().assessments == (assessment,)
    assert session.result().orders == ()


def test_should_flatten_a_long_at_market() -> None:
    session = BacktestSession(settings())
    session.process(bar(0, "5.20", "5.30", "5.10", "5.25"))
    session.submit_manual("CSBR", proposal())
    session.process(bar(1, "5.30", "5.40", "5.20", "5.35"))  # 44 long, stop attached

    session.flatten("CSBR")
    session.process(bar(2, "5.35", "5.40", "5.30", "5.36"))

    closes = [o for o in session.result().orders if o.intent.purpose is Purpose.CLOSE]
    assert [(o.intent.order_type, o.status) for o in closes] == [
        (OrderType.STOP, OrderStatus.CANCELLED),
        (OrderType.MARKET, OrderStatus.FILLED),
    ]
    assert closes[1].quantity == 44
    assert closes[1].intent.origin.kind is OriginKind.MANUAL
    assert session.result().final_snapshot.open_positions == ()


def test_should_refuse_to_flatten_without_a_position() -> None:
    session = BacktestSession(settings())
    session.process(bar(0, "5.20", "5.30", "5.10", "5.25"))

    with pytest.raises(ManualEntryError, match="no open position"):
        session.flatten("CSBR")


def test_should_cancel_a_working_entry_when_flattening() -> None:
    session = BacktestSession(settings())
    session.process(bar(0, "5.20", "5.30", "5.10", "5.25"))
    session.submit_manual("CSBR", proposal())
    session.process(bar(1, "5.30", "5.40", "5.20", "5.35", volume=200))  # 20 of 44 filled
    session.flatten("CSBR")

    entry = session.result().orders[0]
    assert (entry.filled_quantity, entry.status) == (20, OrderStatus.CANCELLED)


def test_should_submit_nothing_automatically_without_a_strategy() -> None:
    bot = BacktestSession(settings(), ScriptedStrategy(on_minute(0, proposal())))
    manual_only = BacktestSession(settings(), None)
    for session in (bot, manual_only):
        session.process(bar(0, "5.20", "5.30", "5.10", "5.25"))
        session.process(bar(1, "5.30", "5.40", "5.20", "5.35"))

    assert len(bot.result().orders) == 2  # entry and its attached stop
    assert manual_only.result().orders == ()
