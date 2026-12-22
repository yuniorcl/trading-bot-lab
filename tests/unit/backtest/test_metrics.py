from dataclasses import replace
from datetime import timedelta
from decimal import Decimal

from trading_bot_lab.backtest.metrics import compute_metrics, max_drawdown
from trading_bot_lab.backtest.runner import EquityPoint
from trading_bot_lab.backtest.trades import ClosedTrade
from trading_bot_lab.domain.trading import Direction

from .builders import SESSION_OPEN

TRADE = ClosedTrade(
    symbol="CSBR",
    direction=Direction.LONG,
    entered_at=SESSION_OPEN,
    exited_at=SESSION_OPEN + timedelta(minutes=5),
    quantity=100,
    average_entry=Decimal("5.00"),
    average_exit=Decimal("5.30"),
    gross=Decimal("30"),
    fees=Decimal("0"),
    net=Decimal("30"),
    initial_risk=Decimal("20"),
    r_multiple=Decimal("1.5"),
    mae=Decimal("0"),
    mfe=Decimal("0"),
)


def _trade(
    net: str, *, symbol: str = "CSBR", direction: Direction = Direction.LONG, day: int = 0
) -> ClosedTrade:
    return replace(
        TRADE,
        net=Decimal(net),
        gross=Decimal(net) + 2,
        fees=Decimal(2),
        r_multiple=Decimal(net) / 20,
        symbol=symbol,
        direction=direction,
        entered_at=SESSION_OPEN + timedelta(days=day),
    )


def _points(*equities: str) -> tuple[EquityPoint, ...]:
    return tuple(
        EquityPoint(SESSION_OPEN + timedelta(minutes=i), Decimal(e) - 3000, Decimal(0), 0, 0)
        for i, e in enumerate(equities)
    )


def test_should_compute_profit_factor_win_rate_and_expectancy() -> None:
    metrics = compute_metrics(
        (_trade("30"), _trade("10"), _trade("-20")),
        equity=_points("3000"),
        initial_equity=Decimal(3000),
    )

    assert metrics.closed_trades == 3
    assert (metrics.winners, metrics.losers, metrics.breakeven) == (2, 1, 0)
    assert metrics.profit_factor == Decimal(2)
    assert metrics.win_rate == Decimal("0.6667")
    assert metrics.expectancy == Decimal("6.6667")
    assert metrics.expectancy_r == Decimal("0.3333")
    assert metrics.average_winner == Decimal(20)
    assert metrics.average_loser == Decimal(-20)
    assert (metrics.net, metrics.fees, metrics.gross) == (Decimal(20), Decimal(6), Decimal(26))


def test_should_leave_profit_factor_undefined_without_losers() -> None:
    metrics = compute_metrics((_trade("30"), _trade("0")), equity=(), initial_equity=Decimal(3000))

    assert metrics.profit_factor is None
    assert metrics.average_loser is None
    assert (metrics.winners, metrics.breakeven) == (1, 1)


def test_should_leave_every_ratio_undefined_without_trades() -> None:
    metrics = compute_metrics((), equity=(), initial_equity=Decimal(3000))

    assert metrics.closed_trades == 0
    assert (metrics.win_rate, metrics.expectancy, metrics.expectancy_r, metrics.profit_factor) == (
        None,
        None,
        None,
        None,
    )
    assert metrics.max_drawdown == Decimal(0)


def test_should_measure_max_drawdown_from_the_previous_peak() -> None:
    usd, pct = max_drawdown(_points("3000", "3050", "3010", "3060", "2990"), Decimal(3000))

    assert (usd, pct) == (Decimal(70), Decimal("2.2876"))


def test_should_break_down_by_direction_symbol_and_day() -> None:
    trades = (
        _trade("30"),
        _trade("-10", symbol="ABCD", direction=Direction.SHORT),
        _trade("5", direction=Direction.SHORT, day=3),
    )

    metrics = compute_metrics(trades, equity=(), initial_equity=Decimal(3000))

    assert {k: (b.trades, b.net) for k, b in metrics.by_direction.items()} == {
        "LONG": (1, Decimal(30)),
        "SHORT": (2, Decimal(-5)),
    }
    assert {k: b.winners for k, b in metrics.by_symbol.items()} == {"ABCD": 0, "CSBR": 2}
    assert list(metrics.by_day) == ["2026-12-18", "2026-12-21"]


def test_should_break_down_by_session_of_the_entry() -> None:
    premarket = replace(_trade("12"), entered_at=SESSION_OPEN - timedelta(minutes=80))  # 08:10 ET
    regular = replace(_trade("-4"), entered_at=SESSION_OPEN + timedelta(minutes=30))  # 10:00 ET

    metrics = compute_metrics((premarket, regular), equity=(), initial_equity=Decimal(3000))

    assert {k: (b.trades, b.net) for k, b in metrics.by_session.items()} == {
        "PREMARKET": (1, Decimal(12)),
        "REGULAR": (1, Decimal(-4)),
    }


def test_should_report_only_the_regular_session_when_no_trade_entered_in_premarket() -> None:
    metrics = compute_metrics((_trade("5"),), equity=(), initial_equity=Decimal(3000))

    assert list(metrics.by_session) == ["REGULAR"]
