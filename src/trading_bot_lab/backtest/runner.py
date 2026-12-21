"""Backtest runner: replays closed bars in `(available_at, symbol)` order through one session.

Per bar, always in this order (change backtest-runner, D1): clock and session -> fills ->
marks and latch -> exits (hybrid rule) -> entries (strategy + risk). Deterministic, no IO.
"""

from collections.abc import Iterable

from trading_bot_lab.backtest.session import (
    BacktestResult,
    BacktestSession,
    BacktestSettings,
    EquityPoint,
)
from trading_bot_lab.backtest.strategy import Strategy
from trading_bot_lab.domain.market_bar import MarketBar
from trading_bot_lab.market_data.calendar import UsEquityCalendar

__all__ = ["BacktestResult", "BacktestSettings", "EquityPoint", "bar_order", "run_backtest"]


def bar_order(bar: MarketBar) -> tuple[object, ...]:
    """The order in which bars are processed: time, then symbol."""
    return (bar.available_at, bar.symbol, bar.open_at)


def run_backtest(
    bars: Iterable[MarketBar],
    strategy: Strategy | None,
    settings: BacktestSettings,
    calendar: UsEquityCalendar | None = None,
) -> BacktestResult:
    session = BacktestSession(settings, strategy, calendar)
    for bar in sorted(bars, key=bar_order):
        session.process(bar)
    return session.result()
