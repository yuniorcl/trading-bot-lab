"""Replay controller over a backtest session (change market-replay, D4).

Nothing advances between commands; the view holds only bars already processed.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from trading_bot_lab.backtest.runner import bar_order
from trading_bot_lab.backtest.session import BacktestSession
from trading_bot_lab.domain.market_bar import MarketBar
from trading_bot_lab.domain.orders import Fill, Order
from trading_bot_lab.risk.policy import RiskAssessment
from trading_bot_lab.risk.snapshot import OpenPosition
from trading_bot_lab.strategies.lower_high_short import session_vwap

RECENT_BARS = 5


@dataclass(frozen=True, slots=True)
class ReplayView:
    at: datetime | None
    bar: MarketBar | None
    processed: int
    total: int
    recent: tuple[MarketBar, ...]
    vwap: Decimal | None
    positions: tuple[OpenPosition, ...]
    working: tuple[Order, ...]
    realized_net: Decimal
    unrealized: Decimal
    new_assessments: tuple[RiskAssessment, ...]
    new_fills: tuple[Fill, ...]

    @property
    def done(self) -> bool:
        return self.processed == self.total


class Replay:
    def __init__(self, bars: Iterable[MarketBar], session: BacktestSession) -> None:
        self._bars = sorted(bars, key=bar_order)
        self.session = session
        self._next = 0
        self._last: MarketBar | None = None
        self._seen_assessments = 0
        self._seen_fills = 0

    def step(self, count: int = 1) -> int:
        """Process up to `count` more bars; returns how many were processed."""
        done = 0
        while done < count and self._next < len(self._bars):
            self._advance()
            done += 1
        return done

    def until(self, instant: datetime) -> int:
        done = 0
        while self._next < len(self._bars) and self._bars[self._next].available_at <= instant:
            self._advance()
            done += 1
        return done

    def to_end(self) -> int:
        return self.step(len(self._bars))

    def upcoming(self) -> MarketBar | None:
        """The next bar to process, without revealing its prices: only its time is used."""
        return self._bars[self._next] if self._next < len(self._bars) else None

    def view_symbol(self) -> str | None:
        """Symbol of the last processed bar: the default target of manual commands."""
        return self._last.symbol if self._last is not None else None

    def view(self) -> ReplayView:
        result = self.session.result()
        new_assessments = result.assessments[self._seen_assessments :]
        new_fills = result.fills[self._seen_fills :]
        self._seen_assessments = len(result.assessments)
        self._seen_fills = len(result.fills)
        current = self._last
        today = self._today(current)
        last_point = result.equity[-1] if result.equity else None
        return ReplayView(
            at=self.session.now,
            bar=current,
            processed=self._next,
            total=len(self._bars),
            recent=today[-RECENT_BARS:],
            vwap=session_vwap(today) if today else None,
            positions=result.final_snapshot.open_positions,
            working=self.session.working_orders(),
            realized_net=last_point.realized_net if last_point else Decimal(0),
            unrealized=last_point.unrealized if last_point else Decimal(0),
            new_assessments=new_assessments,
            new_fills=new_fills,
        )

    def _advance(self) -> None:
        bar = self._bars[self._next]
        self._next += 1
        if self.session.process(bar):
            self._last = bar

    def _today(self, current: MarketBar | None) -> tuple[MarketBar, ...]:
        if current is None:
            return ()
        day = current.open_at.date()
        return tuple(b for b in self.session.history(current.symbol) if b.open_at.date() == day)
