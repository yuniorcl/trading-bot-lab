from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from trading_bot_lab.backtest.runner import BacktestResult, run_backtest
from trading_bot_lab.domain.market_bar import MarketBar
from trading_bot_lab.domain.orders import Order, OrderStatus
from trading_bot_lab.domain.trading import Decision, OrderType, Purpose, Side
from trading_bot_lab.hybrid.plan import BreakevenMode
from trading_bot_lab.risk.limits import RiskLimits

from .builders import (
    REPOSITORY_LIMITS,
    SESSION_OPEN,
    WIDE_LIMITS,
    ScriptedStrategy,
    bar,
    on_minute,
    proposal,
    settings,
)


def _run(
    bars: list[MarketBar], strategy: ScriptedStrategy, limits: RiskLimits = REPOSITORY_LIMITS
) -> BacktestResult:
    return run_backtest(bars, strategy, settings(limits))


def _orders(
    result: BacktestResult, *, purpose: Purpose, order_type: OrderType | None = None
) -> list[Order]:
    return [
        order
        for order in result.orders
        if order.intent.purpose is purpose
        and (order_type is None or order.intent.order_type is order_type)
    ]


# --- Strategy port ----------------------------------------------------------------------------


def test_should_give_the_strategy_only_known_bars() -> None:
    strategy = ScriptedStrategy()
    bars = [bar(m, "5.20", "5.30", "5.10", "5.25") for m in range(3)]
    other = bar(1, "3.00", "3.10", "2.90", "3.05", symbol="ABCD")

    _run([*bars, other], strategy)

    assert len(strategy.seen) == 4
    for current, history in strategy.seen:
        assert all(known.available_at <= current.available_at for known in history)
        assert all(known.symbol == current.symbol for known in history)
        assert history[-1] == current
    assert [len(history) for current, history in strategy.seen if current.symbol == "CSBR"] == [
        1,
        2,
        3,
    ]


# --- Entries ----------------------------------------------------------------------------------


def test_should_fill_an_allowed_entry_on_the_next_bar_only() -> None:
    strategy = ScriptedStrategy(on_minute(0, proposal()))
    bars = [bar(0, "5.20", "5.30", "5.10", "5.25"), bar(1, "5.30", "5.40", "5.20", "5.35")]

    result = _run(bars, strategy)

    (entry,) = _orders(result, purpose=Purpose.OPEN)
    assert entry.quantity == 44
    assert entry.status is OrderStatus.FILLED
    (entry_fill,) = [f for f in result.fills if f.client_order_id == entry.client_order_id]
    assert entry_fill.price == Decimal("5.31590")
    assert entry_fill.filled_at == bars[1].close_at
    assert entry.intent.origin.signal_id == "run1-s00001"
    assert entry.client_order_id == "run1-00001"
    assert entry.submitted_at == bars[0].available_at
    assert result.final_snapshot.open_positions[0].mark == Decimal("5.20")  # bar low, not close


def test_should_mark_a_short_at_the_bar_high() -> None:
    strategy = ScriptedStrategy(on_minute(0, proposal(side=Side.SELL, stop_loss="5.50")))
    bars = [bar(0, "5.20", "5.30", "5.10", "5.25"), bar(1, "5.20", "5.30", "5.15", "5.22")]

    result = _run(bars, strategy)

    assert result.final_snapshot.open_positions[0].mark == Decimal("5.30")


def test_should_not_fill_on_a_bar_that_opened_before_a_delayed_decision() -> None:
    delay = timedelta(seconds=30)
    strategy = ScriptedStrategy(on_minute(0, proposal()))
    bars = [
        replace(b, available_at=b.close_at + delay)
        for b in (
            bar(0, "5.20", "5.30", "5.10", "5.25"),
            bar(1, "5.30", "5.40", "5.20", "5.35"),  # opened before the decision was known
            bar(2, "5.40", "5.50", "5.30", "5.45"),
        )
    ]

    result = _run(bars, strategy)

    (entry,) = _orders(result, purpose=Purpose.OPEN)
    (entry_fill,) = [f for f in result.fills if f.client_order_id == entry.client_order_id]
    assert entry_fill.filled_at == bars[2].close_at


def test_should_keep_a_rejected_assessment_without_submitting() -> None:
    strategy = ScriptedStrategy(on_minute(0, proposal(stop_loss="8.50")))
    bars = [bar(0, "9.00", "9.10", "8.90", "9.00"), bar(1, "9.00", "9.10", "8.90", "9.00")]

    result = _run(bars, strategy)

    assert result.orders == ()
    (assessment,) = result.assessments
    assert assessment.decision.decision is Decision.REJECT
    assert any("maximum symbol price" in reason for reason in assessment.decision.reasons)


def test_should_reject_a_proposal_whose_exit_time_has_passed() -> None:
    strategy = ScriptedStrategy(on_minute(0, proposal(exit_by=SESSION_OPEN)))

    result = _run([bar(0, "5.20", "5.30", "5.10", "5.25")], strategy)

    assert result.orders == ()
    assert any("exit_by" in reason for reason in result.assessments[0].decision.reasons)


# --- Attached stop ----------------------------------------------------------------------------


def test_should_stop_out_in_the_entry_bar_when_it_reaches_the_stop() -> None:
    strategy = ScriptedStrategy(on_minute(0, proposal()))
    bars = [bar(0, "5.20", "5.30", "5.10", "5.25"), bar(1, "5.30", "5.35", "4.95", "5.00")]

    result = _run(bars, strategy)

    stops = _orders(result, purpose=Purpose.CLOSE, order_type=OrderType.STOP)
    assert [stop.status for stop in stops] == [OrderStatus.FILLED]
    assert stops[0].submitted_at == bars[1].open_at
    assert result.final_snapshot.open_positions == ()


# --- Exits ------------------------------------------------------------------------------------


def _target_path() -> tuple[list[MarketBar], ScriptedStrategy]:
    entry = proposal(
        order_type=OrderType.LIMIT,
        limit_price="5.00",
        stop_loss="4.80",
        quantity=100,
        breakeven=BreakevenMode.ENTRY_PRICE,
    )
    bars = [
        bar(0, "5.05", "5.06", "5.01", "5.02"),
        bar(1, "5.05", "5.06", "4.98", "5.02"),  # entry limit traded through: 100 at 5.00
        bar(2, "5.05", "5.22", "5.03", "5.21"),  # close above 1R (5.20): TARGET_1 triggered
        bar(3, "5.21", "5.25", "5.19", "5.22"),  # TARGET_1 fills (marketable at the open)
    ]
    return bars, ScriptedStrategy(on_minute(0, entry))


def test_should_replace_the_stop_with_breakeven_after_the_first_target() -> None:
    bars, strategy = _target_path()

    result = _run(bars, strategy, WIDE_LIMITS)

    stops = _orders(result, purpose=Purpose.CLOSE, order_type=OrderType.STOP)
    assert [(s.quantity, s.intent.stop_price, s.status) for s in stops] == [
        (100, Decimal("4.80"), OrderStatus.CANCELLED),
        (50, Decimal("4.80"), OrderStatus.CANCELLED),
        (50, Decimal("5.00"), OrderStatus.ACCEPTED),
    ]
    (target,) = _orders(result, purpose=Purpose.CLOSE, order_type=OrderType.LIMIT)
    assert (target.quantity, target.intent.limit_price, target.status) == (
        50,
        Decimal("5.20"),
        OrderStatus.FILLED,
    )
    assert result.final_snapshot.open_positions[0].stop == Decimal("5.00")


def test_should_never_have_more_pending_closes_than_the_position() -> None:
    bars, strategy = _target_path()

    result = _run(bars, strategy, WIDE_LIMITS)

    for point in result.equity:
        assert point.pending_close_quantity <= point.position_quantity


def test_should_exit_at_market_when_exit_by_is_reached() -> None:
    exit_by = SESSION_OPEN + timedelta(minutes=3)
    strategy = ScriptedStrategy(on_minute(0, proposal(exit_by=exit_by)))
    bars = [
        bar(0, "5.20", "5.30", "5.10", "5.25"),
        bar(1, "5.30", "5.40", "5.20", "5.35"),  # entry fills
        bar(2, "5.35", "5.40", "5.30", "5.36"),  # available at 14:33 = exit_by: time exit sent
        bar(3, "5.36", "5.40", "5.30", "5.38"),  # time exit fills at the open
    ]

    result = _run(bars, strategy)

    stops = _orders(result, purpose=Purpose.CLOSE, order_type=OrderType.STOP)
    assert [stop.status for stop in stops] == [OrderStatus.CANCELLED]
    (market_exit,) = _orders(result, purpose=Purpose.CLOSE, order_type=OrderType.MARKET)
    assert market_exit.status is OrderStatus.FILLED
    assert market_exit.submitted_at == bars[2].available_at
    assert result.final_snapshot.open_positions == ()


# --- Latch ------------------------------------------------------------------------------------


def test_should_latch_and_reject_later_entries_after_a_large_loss() -> None:
    strategy = ScriptedStrategy({**on_minute(0, proposal()), **on_minute(2, proposal())})
    bars = [
        bar(0, "5.20", "5.30", "5.10", "5.25"),
        bar(1, "5.30", "5.40", "5.20", "5.35"),  # entry fills (44)
        bar(2, "4.50", "4.60", "4.40", "4.50"),  # gap through the stop: loss well above 35
    ]

    result = _run(bars, strategy)

    assert result.final_snapshot.daily_loss_latched
    assert result.final_snapshot.realized_net_today < Decimal("-35")
    last = result.assessments[-1]
    assert last.decision.decision is Decision.REJECT
    assert any("latched" in reason or "daily loss" in reason for reason in last.decision.reasons)


# --- Sessions ---------------------------------------------------------------------------------


def test_should_skip_premarket_bars_without_calling_the_strategy() -> None:
    strategy = ScriptedStrategy()
    premarket = bar(
        0, "5.20", "5.30", "5.10", "5.25", start=datetime(2026, 12, 18, 13, 0, tzinfo=UTC)
    )

    result = _run([premarket, bar(0, "5.20", "5.30", "5.10", "5.25")], strategy)

    assert result.skipped_bars == 1
    assert [current.open_at for current, _ in strategy.seen] == [SESSION_OPEN]
    assert len(result.equity) == 1


def test_should_expire_working_orders_and_start_a_new_session_on_the_next_day() -> None:
    next_day = datetime(2026, 12, 21, 14, 30, tzinfo=UTC)
    entry = proposal(
        order_type=OrderType.LIMIT,
        limit_price="4.10",
        stop_loss="4.00",
        exit_by=next_day + timedelta(hours=1),
    )
    strategy = ScriptedStrategy(on_minute(0, entry))
    bars = [
        bar(0, "5.20", "5.30", "5.10", "5.25"),
        bar(1, "5.20", "5.30", "5.10", "5.25"),
        bar(0, "5.20", "5.30", "5.10", "5.25", start=next_day),
    ]

    result = _run(bars, strategy)

    (order,) = result.orders
    assert order.status is OrderStatus.EXPIRED
    assert result.final_snapshot.session_day == next_day.date()
    assert result.final_snapshot.pending_entries == ()


# --- Trace and determinism --------------------------------------------------------------------


def test_should_record_one_equity_point_per_processed_bar() -> None:
    bars, strategy = _target_path()

    result = _run(bars, strategy, WIDE_LIMITS)

    assert [point.at for point in result.equity] == [b.available_at for b in bars]
    last = result.equity[-1]
    assert last.realized_net == result.final_snapshot.equity - Decimal("3000.00")
    # 50 shares left at 5.00, marked at the last close 5.22
    assert last.unrealized == Decimal("11.00")


def test_should_give_equal_results_for_the_same_run() -> None:
    bars, strategy = _target_path()
    _, again = _target_path()

    assert _run(bars, strategy, WIDE_LIMITS) == _run(bars, again, WIDE_LIMITS)


def test_should_size_a_short_entry_with_locate() -> None:
    strategy = ScriptedStrategy(on_minute(0, proposal(side=Side.SELL, stop_loss="5.50")))
    bars = [bar(0, "5.20", "5.30", "5.10", "5.25"), bar(1, "5.20", "5.30", "5.15", "5.22")]

    result = _run(bars, strategy)

    (entry,) = _orders(result, purpose=Purpose.OPEN)
    assert entry.quantity == 37
    assert entry.status is OrderStatus.FILLED
    assert result.final_snapshot.open_positions[0].direction.value == "SHORT"


def test_should_process_bars_in_time_then_symbol_order() -> None:
    strategy = ScriptedStrategy()
    late = bar(1, "5.20", "5.30", "5.10", "5.25")
    early_b = bar(0, "3.00", "3.10", "2.90", "3.05", symbol="BBBB")
    early_a = bar(0, "3.00", "3.10", "2.90", "3.05", symbol="AAAA")

    _run([late, early_b, early_a], strategy)

    assert [(current.symbol, current.open_at.minute) for current, _ in strategy.seen] == [
        ("AAAA", 30),
        ("BBBB", 30),
        ("CSBR", 31),
    ]
