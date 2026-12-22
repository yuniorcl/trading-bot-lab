"""Premarket bars and execution in the session (change premarket-session, ADR-014).

2026-12-18 is a winter Friday: 08:00 ET is 13:00 UTC and the regular open is 14:30 UTC.
"""

from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal

from trading_bot_lab.backtest.premarket import PremarketExecution
from trading_bot_lab.backtest.session import BacktestSession
from trading_bot_lab.domain.orders import Order, OrderStatus
from trading_bot_lab.domain.trading import OrderType, Purpose, Side
from trading_bot_lab.risk.costs import CostEstimate

from .builders import COSTS, SESSION_OPEN, ScriptedStrategy, bar, on_minute, proposal, settings

PREMARKET = datetime(2026, 12, 18, 13, 0, tzinfo=UTC)  # 08:00 ET
EXECUTION = PremarketExecution(
    costs=replace(COSTS, adverse_slippage_bps=Decimal("60")),
    participation_pct=Decimal("5"),
    limit_offset_bps=Decimal("50"),
)
SHORT = proposal(side=Side.SELL, stop_loss="4.20", quantity=1000)


def _session(*script: dict[datetime, list], premarket: bool = True) -> BacktestSession:  # type: ignore[type-arg]
    plan: dict[datetime, list] = {}  # type: ignore[type-arg]
    for entry in script:
        plan.update(entry)
    run = replace(settings(), premarket=EXECUTION) if premarket else settings()
    return BacktestSession(run, ScriptedStrategy(plan))


def _pm(minute: int, o: str, h: str, low: str, c: str, volume: int = 100000):  # type: ignore[no-untyped-def]
    return bar(minute, o, h, low, c, volume=volume, start=PREMARKET)


def _orders(session: BacktestSession, purpose: Purpose) -> list[Order]:
    return [o for o in session.result().orders if o.intent.purpose is purpose]


# --- 2.1 Session bars ----------------------------------------------------------------


def test_should_skip_premarket_bars_when_premarket_is_disabled() -> None:
    strategy = ScriptedStrategy()
    session = BacktestSession(settings(), strategy)

    assert session.process(_pm(0, "4.00", "4.05", "3.95", "4.00")) is False
    assert strategy.seen == []
    assert session.result().skipped_bars == 1


def test_should_process_premarket_bars_when_premarket_is_enabled() -> None:
    strategy = ScriptedStrategy()
    session = BacktestSession(replace(settings(), premarket=EXECUTION), strategy)

    assert session.process(_pm(0, "4.00", "4.05", "3.95", "4.00")) is True
    assert len(strategy.seen) == 1


def test_should_skip_after_hours_bars_even_with_premarket_enabled() -> None:
    session = BacktestSession(replace(settings(), premarket=EXECUTION), ScriptedStrategy())
    after_hours = bar(
        0, "4.00", "4.05", "3.95", "4.00", start=datetime(2026, 12, 18, 21, 30, tzinfo=UTC)
    )

    assert session.process(after_hours) is False


def test_should_start_the_new_day_with_its_first_premarket_bar() -> None:
    session = _session(on_minute(0, proposal(order_type=OrderType.LIMIT, limit_price="4.00",
                                             stop_loss="3.80")))  # fmt: skip
    session.process(bar(0, "4.50", "4.60", "4.40", "4.50"))  # the limit stays working
    monday_04_00 = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)

    session.process(bar(0, "4.50", "4.60", "4.40", "4.50", start=monday_04_00))

    (entry,) = _orders(session, Purpose.OPEN)
    assert entry.status is OrderStatus.EXPIRED


# --- 2.3 / 2.4 Entries ---------------------------------------------------------------


def test_should_submit_a_premarket_market_entry_as_a_marketable_limit() -> None:
    session = _session(on_minute(0, SHORT, start=PREMARKET))

    session.process(_pm(0, "4.00", "4.05", "3.95", "4.00"))

    (entry,) = _orders(session, Purpose.OPEN)
    assert (entry.intent.order_type, entry.intent.limit_price) == (OrderType.LIMIT, Decimal("3.98"))


def test_should_cancel_a_premarket_entry_that_the_next_bar_does_not_fill() -> None:
    session = _session(on_minute(0, SHORT, start=PREMARKET))
    session.process(_pm(0, "4.00", "4.05", "3.95", "4.00"))

    session.process(_pm(1, "3.97", "3.98", "3.90", "3.92"))  # never above 3.98
    session.process(_pm(2, "4.00", "4.05", "3.99", "4.02"))

    (entry,) = _orders(session, Purpose.OPEN)
    assert (entry.status, entry.filled_quantity) == (OrderStatus.CANCELLED, 0)
    assert session.result().fills == ()


def test_should_keep_the_filled_part_of_a_premarket_entry_and_cancel_the_rest() -> None:
    session = _session(on_minute(0, SHORT, start=PREMARKET))
    session.process(_pm(0, "4.00", "4.05", "3.95", "4.00"))

    session.process(_pm(1, "4.00", "4.05", "3.99", "4.01", volume=200))  # 5 % of 200 = 10

    (entry,) = _orders(session, Purpose.OPEN)
    assert (entry.status, entry.filled_quantity) == (OrderStatus.CANCELLED, 10)


def test_should_fill_premarket_orders_with_premarket_slippage() -> None:
    session = _session(on_minute(0, SHORT, start=PREMARKET))
    session.process(_pm(0, "4.00", "4.05", "3.95", "4.00"))

    session.process(_pm(1, "4.10", "4.12", "4.05", "4.08"))

    (entry_fill,) = session.result().fills
    assert entry_fill.price == Decimal("4.0754")  # 4.10 minus 60 bps, above the 3.98 limit


def test_should_size_a_premarket_entry_with_premarket_costs() -> None:
    premarket = _session(on_minute(0, SHORT, start=PREMARKET))
    premarket.process(_pm(0, "4.00", "4.05", "3.95", "4.00"))
    regular = _session(on_minute(0, SHORT), premarket=False)
    regular.process(bar(0, "4.00", "4.05", "3.95", "4.00"))

    (pm_entry,) = _orders(premarket, Purpose.OPEN)
    (rth_entry,) = _orders(regular, Purpose.OPEN)
    assert pm_entry.decision.authorised_quantity < rth_entry.decision.authorised_quantity


# --- 2.5 Mental stop -----------------------------------------------------------------


def _open_short() -> BacktestSession:
    session = _session(on_minute(0, SHORT, start=PREMARKET))
    session.process(_pm(0, "4.00", "4.05", "3.95", "4.00"))
    session.process(_pm(1, "3.99", "4.02", "3.97", "4.00"))  # SELL LIMIT 3.98 fills
    return session


def test_should_not_submit_stop_orders_in_premarket() -> None:
    session = _open_short()

    assert all(o.intent.order_type is not OrderType.STOP for o in session.result().orders)
    assert session.snapshot() is not None
    assert len(session.result().fills) == 1


def test_should_trigger_the_mental_stop_and_close_from_the_next_bar() -> None:
    session = _open_short()

    session.process(_pm(2, "4.10", "4.25", "4.08", "4.22"))  # high reaches the 4.20 stop

    assert len(session.result().fills) == 1  # no stop fill on the reaching bar
    (close,) = [o for o in session.working_orders() if o.intent.purpose is Purpose.CLOSE
                and o.intent.side is Side.BUY and o.intent.order_type is OrderType.LIMIT
                and o.intent.limit_price == Decimal("4.25")]  # fmt: skip
    assert close.intent.quantity == close.remaining_quantity


def test_should_reprice_the_mental_stop_close_until_filled_beyond_one_r() -> None:
    session = _open_short()
    session.process(_pm(2, "4.10", "4.25", "4.08", "4.22"))  # trigger; BUY LIMIT 4.25

    session.process(_pm(3, "4.30", "4.35", "4.26", "4.31"))  # gaps over 4.25: no fill
    session.process(_pm(4, "4.33", "4.36", "4.30", "4.34"))  # re-priced 4.34 fills

    entry_fill, stop_fill = session.result().fills
    assert stop_fill.side is Side.BUY and stop_fill.price == Decimal("4.34")
    initial_risk = Decimal("4.20") - entry_fill.price
    assert stop_fill.price - entry_fill.price > initial_risk  # a loss beyond 1R


def test_should_trigger_the_mental_stop_on_the_entry_bar() -> None:
    session = _session(on_minute(0, SHORT, start=PREMARKET))
    session.process(_pm(0, "4.00", "4.05", "3.95", "4.00"))

    session.process(_pm(1, "3.99", "4.21", "3.97", "4.10"))  # fills at 3.98, then reaches 4.20

    assert len(session.result().fills) == 1
    assert any(o.intent.side is Side.BUY and o.intent.order_type is OrderType.LIMIT
               for o in session.working_orders())  # fmt: skip


# --- 2.6 Handover and targets --------------------------------------------------------


def test_should_attach_the_native_stop_on_the_first_regular_bar() -> None:
    session = _open_short()

    session.process(bar(0, "3.95", "4.00", "3.90", "3.96"))  # 09:30 ET

    stops = [o for o in session.working_orders() if o.intent.order_type is OrderType.STOP]
    assert [o.intent.stop_price for o in stops] == [Decimal("4.20")]


def test_should_close_at_market_on_the_open_when_the_mental_stop_already_triggered() -> None:
    session = _open_short()
    late = datetime(2026, 12, 18, 14, 28, tzinfo=UTC)  # 09:28 ET
    session.process(bar(0, "4.10", "4.25", "4.08", "4.22", start=late))  # trigger
    session.process(bar(0, "4.40", "4.45", "4.38", "4.40", start=SESSION_OPEN))  # 09:30, no fill

    closes = [o for o in session.working_orders() if o.intent.purpose is Purpose.CLOSE]
    assert [o.intent.order_type for o in closes] == [OrderType.MARKET]


def test_should_fill_a_premarket_target_as_a_limit() -> None:
    session = _open_short()
    session.process(_pm(2, "3.90", "3.92", "3.74", "3.75"))  # reaches 1R: target limit 3.76

    session.process(_pm(3, "3.78", "3.80", "3.70", "3.72"))

    target = [f for f in session.result().fills if f.side is Side.BUY]
    assert [f.price for f in target] == [Decimal("3.76")]


def test_should_use_regular_costs_on_regular_bars_of_a_premarket_run() -> None:
    session = _session(on_minute(0, SHORT))
    session.process(bar(0, "4.00", "4.05", "3.95", "4.00"))

    session.process(bar(1, "4.10", "4.12", "4.05", "4.08"))

    (entry_fill,) = session.result().fills
    assert entry_fill.price == Decimal("4.08770")  # MARKET at the open minus 30 bps


def test_should_leave_cost_estimate_type_untouched() -> None:
    assert isinstance(EXECUTION.costs, CostEstimate)
