"""Metrics of a backtest run, as defined in docs/validation.md (change backtest-metrics-report).

A ratio without a denominator is None, never 0 or infinity (D4).
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal

from trading_bot_lab.backtest.runner import BacktestResult, EquityPoint
from trading_bot_lab.backtest.trades import ClosedTrade, ratio
from trading_bot_lab.domain.trading import Purpose
from trading_bot_lab.market_data.calendar import NEW_YORK, REGULAR_OPEN_ET

ZERO = Decimal(0)
HUNDRED = Decimal(100)


@dataclass(frozen=True, slots=True)
class EntryStats:
    proposed: int
    submitted: int
    rejected: int
    filled: int
    fill_ratio: Decimal | None


NO_ENTRIES = EntryStats(0, 0, 0, 0, None)


@dataclass(frozen=True, slots=True)
class Breakdown:
    trades: int
    winners: int
    net: Decimal


@dataclass(frozen=True, slots=True)
class Metrics:
    closed_trades: int
    winners: int
    losers: int
    breakeven: int
    gross: Decimal
    fees: Decimal
    net: Decimal
    win_rate: Decimal | None
    profit_factor: Decimal | None
    expectancy: Decimal | None
    expectancy_r: Decimal | None
    average_winner: Decimal | None
    average_loser: Decimal | None
    max_drawdown: Decimal
    max_drawdown_pct: Decimal | None
    turnover: Decimal
    entries: EntryStats
    by_direction: dict[str, Breakdown]
    by_symbol: dict[str, Breakdown]
    by_day: dict[str, Breakdown]
    by_session: dict[str, Breakdown]


def entry_stats(result: BacktestResult) -> EntryStats:
    entries = [order for order in result.orders if order.intent.purpose is Purpose.OPEN]
    filled = sum(1 for order in entries if order.filled_quantity > 0)
    return EntryStats(
        proposed=result.entries_proposed,
        submitted=len(entries),
        rejected=result.entries_proposed - len(entries),
        filled=filled,
        fill_ratio=ratio(Decimal(filled), Decimal(len(entries))) if entries else None,
    )


def compute_metrics(
    closed: Sequence[ClosedTrade],
    *,
    equity: Sequence[EquityPoint],
    initial_equity: Decimal,
    entries: EntryStats = NO_ENTRIES,
) -> Metrics:
    nets = [trade.net for trade in closed]
    wins = [net for net in nets if net > 0]
    losses = [net for net in nets if net < 0]
    rs = [trade.r_multiple for trade in closed if trade.r_multiple is not None]
    drawdown, drawdown_pct = max_drawdown(equity, initial_equity)
    count = len(closed)
    return Metrics(
        closed_trades=count,
        winners=len(wins),
        losers=len(losses),
        breakeven=count - len(wins) - len(losses),
        gross=sum((t.gross for t in closed), ZERO),
        fees=sum((t.fees for t in closed), ZERO),
        net=sum(nets, ZERO),
        win_rate=ratio(Decimal(len(wins)), Decimal(count)) if count else None,
        profit_factor=ratio(sum(wins, ZERO), -sum(losses, ZERO)) if losses else None,
        expectancy=ratio(sum(nets, ZERO), Decimal(count)) if count else None,
        expectancy_r=ratio(sum(rs, ZERO), Decimal(len(rs))) if rs else None,
        average_winner=ratio(sum(wins, ZERO), Decimal(len(wins))) if wins else None,
        average_loser=ratio(sum(losses, ZERO), Decimal(len(losses))) if losses else None,
        max_drawdown=drawdown,
        max_drawdown_pct=drawdown_pct,
        turnover=sum(
            (t.average_entry * t.quantity + t.average_exit * t.quantity for t in closed), ZERO
        ),
        entries=entries,
        by_direction=_breakdown(closed, lambda t: t.direction.value),
        by_symbol=_breakdown(closed, lambda t: t.symbol),
        by_day=_breakdown(closed, lambda t: t.entered_at.astimezone(NEW_YORK).date().isoformat()),
        by_session=_breakdown(closed, _session_of_entry),
    )


def _session_of_entry(trade: ClosedTrade) -> str:
    """PREMARKET before 09:30 ET, REGULAR otherwise (only these two are simulated, ADR-014)."""
    return (
        "PREMARKET" if trade.entered_at.astimezone(NEW_YORK).time() < REGULAR_OPEN_ET else "REGULAR"
    )


def max_drawdown(
    equity: Sequence[EquityPoint], initial_equity: Decimal
) -> tuple[Decimal, Decimal | None]:
    """Largest fall from a previous peak of initial + realized + unrealized, in USD and % (D5)."""
    peak = initial_equity
    worst = ZERO
    worst_peak = peak
    for point in equity:
        value = initial_equity + point.realized_net + point.unrealized
        if value > peak:
            peak = value
        if peak - value > worst:
            worst, worst_peak = peak - value, peak
    if worst == 0:
        return ZERO, ZERO
    return worst, ratio(worst * HUNDRED, worst_peak) if worst_peak > 0 else None


def _breakdown(
    closed: Sequence[ClosedTrade], key: Callable[[ClosedTrade], str]
) -> dict[str, Breakdown]:
    groups: dict[str, list[ClosedTrade]] = {}
    for trade in closed:
        groups.setdefault(key(trade), []).append(trade)
    return {
        name: Breakdown(
            trades=len(trades),
            winners=sum(1 for t in trades if t.net > 0),
            net=sum((t.net for t in trades), ZERO),
        )
        for name, trades in sorted(groups.items())
    }
