"""Trades of a backtest run, rebuilt from its fills (change backtest-metrics-report, D1-D3).

A trade runs from the fill that leaves a symbol non-flat to the fill that leaves it flat.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_HALF_EVEN, Decimal

from trading_bot_lab.backtest.runner import BacktestResult
from trading_bot_lab.domain.market_bar import MarketBar
from trading_bot_lab.domain.orders import Fill
from trading_bot_lab.domain.trading import Direction, Purpose, Side

RATIO = Decimal("0.0001")


def ratio(numerator: Decimal, denominator: Decimal) -> Decimal:
    """A derived figure, rounded half-even to 4 decimals so reports stay readable and stable."""
    return (numerator / denominator).quantize(RATIO, rounding=ROUND_HALF_EVEN)


@dataclass(frozen=True, slots=True)
class ClosedTrade:
    symbol: str
    direction: Direction
    entered_at: datetime
    exited_at: datetime
    quantity: int
    average_entry: Decimal
    average_exit: Decimal
    gross: Decimal
    fees: Decimal
    net: Decimal
    initial_risk: Decimal
    r_multiple: Decimal | None
    mae: Decimal | None
    mfe: Decimal | None


@dataclass(frozen=True, slots=True)
class OpenTrade:
    symbol: str
    direction: Direction
    entered_at: datetime
    quantity: int
    held: int
    average_entry: Decimal
    fees: Decimal


@dataclass(frozen=True, slots=True)
class TradeBook:
    closed: tuple[ClosedTrade, ...]
    open: tuple[OpenTrade, ...]


@dataclass(slots=True)
class _Building:
    first: Fill
    direction: Direction
    entries: list[Fill] = field(default_factory=list)
    exits: list[Fill] = field(default_factory=list)

    @property
    def held(self) -> int:
        return sum(f.quantity for f in self.entries) - sum(f.quantity for f in self.exits)


def trades_of(result: BacktestResult, bars: Iterable[MarketBar]) -> TradeBook:
    """Trades of a run: the stop of each entry comes from its order's intent."""
    stops = {
        order.client_order_id: order.intent.stop_loss
        for order in result.orders
        if order.intent.purpose is Purpose.OPEN and order.intent.stop_loss is not None
    }
    return build_trades(result.fills, stops, bars=tuple(bars))


def build_trades(
    fills: Iterable[Fill], stop_losses: Mapping[str, Decimal], *, bars: Sequence[MarketBar]
) -> TradeBook:
    building: dict[str, _Building] = {}
    closed: list[ClosedTrade] = []
    for fill in sorted(fills, key=lambda f: (f.filled_at, f.fill_id)):
        current = building.get(fill.symbol)
        if current is None:
            direction = Direction.LONG if fill.side is Side.BUY else Direction.SHORT
            current = building[fill.symbol] = _Building(fill, direction)
        opens = (fill.side is Side.BUY) == (current.direction is Direction.LONG)
        (current.entries if opens else current.exits).append(fill)
        if current.held == 0:
            closed.append(_close(current, stop_losses, bars))
            del building[fill.symbol]
    still_open = tuple(_open(current) for current in building.values())
    closed.sort(key=lambda t: (t.entered_at, t.symbol))
    return TradeBook(
        tuple(closed), tuple(sorted(still_open, key=lambda t: (t.entered_at, t.symbol)))
    )


def _close(
    trade: _Building, stop_losses: Mapping[str, Decimal], bars: Sequence[MarketBar]
) -> ClosedTrade:
    quantity = sum(f.quantity for f in trade.entries)
    entry = _average(trade.entries)
    exit_price = _average(trade.exits)
    sign = 1 if trade.direction is Direction.LONG else -1
    gross = sign * (_notional(trade.exits) - _notional(trade.entries))
    fees = sum((f.commission for f in (*trade.entries, *trade.exits)), Decimal(0))
    net = gross - fees
    stop = stop_losses.get(trade.first.client_order_id)
    initial_risk = abs(entry - stop) * quantity if stop is not None else Decimal(0)
    exited_at = trade.exits[-1].filled_at
    mae, mfe = _excursions(trade, entry, exited_at, bars)
    return ClosedTrade(
        symbol=trade.first.symbol,
        direction=trade.direction,
        entered_at=trade.first.filled_at,
        exited_at=exited_at,
        quantity=quantity,
        average_entry=entry,
        average_exit=exit_price,
        gross=gross,
        fees=fees,
        net=net,
        initial_risk=initial_risk,
        r_multiple=ratio(net, initial_risk) if initial_risk > 0 else None,
        mae=mae,
        mfe=mfe,
    )


def _open(trade: _Building) -> OpenTrade:
    return OpenTrade(
        symbol=trade.first.symbol,
        direction=trade.direction,
        entered_at=trade.first.filled_at,
        quantity=sum(f.quantity for f in trade.entries),
        held=trade.held,
        average_entry=_average(trade.entries),
        fees=sum((f.commission for f in (*trade.entries, *trade.exits)), Decimal(0)),
    )


def _excursions(
    trade: _Building, entry: Decimal, exited_at: datetime, bars: Sequence[MarketBar]
) -> tuple[Decimal | None, Decimal | None]:
    """Per-share MAE/MFE from the bars of the trade; approximate within a bar (D3)."""
    inside = [
        b
        for b in bars
        if b.symbol == trade.first.symbol and trade.first.filled_at <= b.close_at <= exited_at
    ]
    if not inside:
        return None, None
    low = min(b.low for b in inside)
    high = max(b.high for b in inside)
    if trade.direction is Direction.LONG:
        return max(entry - low, Decimal(0)), max(high - entry, Decimal(0))
    return max(high - entry, Decimal(0)), max(entry - low, Decimal(0))


def _notional(fills: Sequence[Fill]) -> Decimal:
    return sum((f.price * f.quantity for f in fills), Decimal(0))


def _average(fills: Sequence[Fill]) -> Decimal:
    return _notional(fills) / sum(f.quantity for f in fills)
