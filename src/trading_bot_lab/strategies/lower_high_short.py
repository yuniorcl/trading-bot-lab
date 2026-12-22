"""Lower High SHORT v0.1.0 (change first-strategy-hypothesis; rules approved 2026-12-22).

On 1-minute regular-session bars, using only bars already closed:
- swing high: high strictly above the highs of N bars on each side, confirmed when the N-th
  later bar is known (D1);
- setup: the latest confirmed swing high H2 is below the previous one H1; support is the lowest
  low strictly between them;
- trigger: the first bar after H2's confirmation that closes below the support, unless a bar
  traded at or above the stop first (D2);
- filters at the trigger: price range, below session VWAP, entry window, watchlist, one entry
  per symbol and day (D3).
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time
from decimal import Decimal

from trading_bot_lab.backtest.strategy import EntryProposal
from trading_bot_lab.domain.market_bar import MarketBar, Timeframe
from trading_bot_lab.domain.trading import OrderType, Side, round_up_to_increment
from trading_bot_lab.hybrid.plan import BreakevenMode, Target
from trading_bot_lab.market_data.calendar import NEW_YORK
from trading_bot_lab.strategies.config import LowerHighShortConfig

THREE = Decimal(3)

Eligibility = Callable[[str, datetime], bool]
"""Whether the universe (the watchlist) allows the symbol at that instant."""


def confirmed_swing_highs(bars: Sequence[MarketBar], side_bars: int) -> list[int]:
    """Indices of swing highs whose later `side_bars` bars are known (D1); ties are not swings."""
    return [
        i
        for i in range(side_bars, len(bars) - side_bars)
        if all(
            bars[i].high > bars[j].high for j in range(i - side_bars, i + side_bars + 1) if j != i
        )
    ]


def session_vwap(bars: Sequence[MarketBar]) -> Decimal | None:
    volume = sum(b.volume for b in bars)
    if volume == 0:
        return None
    return sum(((b.high + b.low + b.close) / THREE * b.volume for b in bars), Decimal(0)) / volume


@dataclass
class LowerHighShort:
    config: LowerHighShortConfig
    is_eligible: Eligibility
    _entered: set[tuple[str, date]] = field(default_factory=set)

    @property
    def strategy_id(self) -> str:
        return self.config.id

    @property
    def version(self) -> str:
        return self.config.version

    def on_bar(self, bar: MarketBar, history: Sequence[MarketBar]) -> Sequence[EntryProposal]:
        if bar.timeframe is not Timeframe.ONE_MINUTE:
            raise ValueError(f"{self.strategy_id} runs on 1-minute bars, got {bar.timeframe}")
        day = bar.open_at.astimezone(NEW_YORK).date()
        if (bar.symbol, day) in self._entered:
            return ()
        today = [b for b in history if b.open_at.astimezone(NEW_YORK).date() == day]
        proposal = self._evaluate(bar, today, day)
        if proposal is None:
            return ()
        self._entered.add((bar.symbol, day))
        return (proposal,)

    def _evaluate(self, bar: MarketBar, today: list[MarketBar], day: date) -> EntryProposal | None:
        rules = self.config.rule_parameters
        n = rules.swing_confirmation_bars
        swings = confirmed_swing_highs(today, n)
        if len(swings) < 2:
            return None
        first, second = swings[-2], swings[-1]
        h1, h2 = today[first].high, today[second].high
        if h2 >= h1:
            return None
        support = min(b.low for b in today[first + 1 : second])
        stop = round_up_to_increment(h2 + rules.stop_offset)
        current = len(today) - 1
        after = today[second + n + 1 : current + 1]
        if not after or any(b.high >= stop for b in after):
            return None
        breaks = [i for i, b in enumerate(after) if b.close < support]
        if not breaks or breaks[0] != len(after) - 1:  # only the first close below the support
            return None
        vwap = session_vwap(today)
        if not self._passes_filters(bar, vwap):
            return None
        return self._proposal(bar, day, h1, h2, support, stop, vwap, today[first], today[second])

    def _passes_filters(self, bar: MarketBar, vwap: Decimal | None) -> bool:
        filters = self.config.filters
        window = self.config.entry_window
        local = bar.available_at.astimezone(NEW_YORK).time()
        return (
            filters.min_price <= bar.close <= filters.max_price
            and (not filters.below_vwap or (vwap is not None and bar.close < vwap))
            and window.start_et <= local <= window.end_et
            and self.is_eligible(bar.symbol, bar.available_at)
        )

    def _proposal(
        self,
        bar: MarketBar,
        day: date,
        h1: Decimal,
        h2: Decimal,
        support: Decimal,
        stop: Decimal,
        vwap: Decimal | None,
        h1_bar: MarketBar,
        h2_bar: MarketBar,
    ) -> EntryProposal:
        exits = self.config.exits
        return EntryProposal(
            side=Side.SELL,
            order_type=OrderType.MARKET,
            quantity=self.config.rule_parameters.requested_quantity,
            limit_price=None,
            stop_price=None,
            stop_loss=stop,
            targets=tuple(Target(t.r_multiple, t.fraction) for t in exits.targets),
            breakeven=BreakevenMode[exits.breakeven],
            exit_by=_utc(day, exits.time_exit_et),
            evidence=(
                ("h1", str(h1)),
                ("h1_at", h1_bar.open_at.isoformat()),
                ("h2", str(h2)),
                ("h2_at", h2_bar.open_at.isoformat()),
                ("support", str(support)),
                ("vwap", f"{vwap:.4f}" if vwap is not None else "none"),
                ("close", str(bar.close)),
            ),
        )


def _utc(day: date, local: time) -> datetime:
    return datetime.combine(day, local, tzinfo=NEW_YORK).astimezone(UTC)
