"""Hand-made bars and scripted strategies for runner tests (real classes, no mocks).

2026-12-18 is a Friday in winter: the regular session is 14:30-21:00 UTC.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from trading_bot_lab.backtest.runner import BacktestSettings
from trading_bot_lab.backtest.strategy import EntryProposal
from trading_bot_lab.domain.market_bar import MarketBar, Timeframe
from trading_bot_lab.domain.trading import OrderType, Side
from trading_bot_lab.hybrid.plan import BreakevenMode, Target
from trading_bot_lab.risk.costs import CostEstimate
from trading_bot_lab.risk.limits import RiskLimits
from trading_bot_lab.risk.policy import ShortAvailability

SESSION_OPEN = datetime(2026, 12, 18, 14, 30, tzinfo=UTC)
COSTS = CostEstimate(
    commission_per_share=Decimal("0.005"),
    min_commission_per_order=Decimal("1.00"),
    adverse_slippage_bps=Decimal("30"),
    regulatory_fee_per_share_sold=Decimal("0.0003"),
    locate_cost_bps=Decimal("100"),
)
REPOSITORY_LIMITS = RiskLimits(
    max_risk_per_trade=Decimal("15.00"),
    daily_loss_limit=Decimal("35.00"),
    max_concurrent_symbols=2,
    max_symbol_price=Decimal("8.00"),
    max_gross_exposure_equity_multiple=Decimal("1.00"),
    max_position_equity_fraction=Decimal("0.25"),
)
WIDE_LIMITS = RiskLimits(
    max_risk_per_trade=Decimal("100.00"),
    daily_loss_limit=Decimal("200.00"),
    max_concurrent_symbols=2,
    max_symbol_price=Decimal("8.00"),
    max_gross_exposure_equity_multiple=Decimal("1.00"),
    max_position_equity_fraction=Decimal("0.25"),
)
HALF_AND_HALF = (Target(Decimal(1), Decimal("0.5")), Target(Decimal(2), Decimal("0.5")))


def settings(limits: RiskLimits = REPOSITORY_LIMITS) -> BacktestSettings:
    return BacktestSettings(
        run_id="run1",
        initial_equity=Decimal("3000.00"),
        limits=limits,
        costs=COSTS,
        participation_pct=Decimal("10"),
        short_availability=ShortAvailability.AVAILABLE,
    )


def bar(
    minute: int,
    o: str,
    h: str,
    low: str,
    c: str,
    *,
    volume: int = 100000,
    symbol: str = "CSBR",
    start: datetime = SESSION_OPEN,
) -> MarketBar:
    open_at = start + timedelta(minutes=minute)
    return MarketBar(
        symbol=symbol,
        timeframe=Timeframe.ONE_MINUTE,
        open_at=open_at,
        close_at=open_at + timedelta(minutes=1),
        available_at=open_at + timedelta(minutes=1),
        open=Decimal(o),
        high=Decimal(h),
        low=Decimal(low),
        close=Decimal(c),
        volume=volume,
        feed="sip",
    )


def proposal(
    *,
    side: Side = Side.BUY,
    order_type: OrderType = OrderType.MARKET,
    quantity: int = 1000,
    limit_price: str | None = None,
    stop_loss: str = "5.00",
    targets: tuple[Target, ...] = HALF_AND_HALF,
    breakeven: BreakevenMode = BreakevenMode.NONE,
    exit_by: datetime = SESSION_OPEN + timedelta(hours=6),
) -> EntryProposal:
    return EntryProposal(
        side=side,
        order_type=order_type,
        quantity=quantity,
        limit_price=Decimal(limit_price) if limit_price else None,
        stop_price=None,
        stop_loss=Decimal(stop_loss),
        targets=targets,
        breakeven=breakeven,
        exit_by=exit_by,
        evidence=(("rule", "scripted"),),
    )


@dataclass
class ScriptedStrategy:
    """Proposes the given entries on the bars opening at the given minutes; records history."""

    script: dict[datetime, list[EntryProposal]] = field(default_factory=dict)
    strategy_id: str = "scripted"
    version: str = "0.1.0"
    seen: list[tuple[MarketBar, tuple[MarketBar, ...]]] = field(default_factory=list)

    def on_bar(self, bar: MarketBar, history: Sequence[MarketBar]) -> Sequence[EntryProposal]:
        self.seen.append((bar, tuple(history)))
        return self.script.get(bar.open_at, [])


def on_minute(
    minute: int, *proposals: EntryProposal, start: datetime = SESSION_OPEN
) -> dict[datetime, list[EntryProposal]]:
    return {start + timedelta(minutes=minute): list(proposals)}


Factory = Callable[[], ScriptedStrategy]
