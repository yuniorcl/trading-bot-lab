"""Run a configured strategy on stored bars and a watchlist, and write its report.

No network. Exit status: 0 report written, 1 nothing written (bad input or existing report).
"""

import argparse
import hashlib
import sys
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

from trading_bot_lab.backtest.manifest import build_manifest
from trading_bot_lab.backtest.metrics import compute_metrics, entry_stats
from trading_bot_lab.backtest.report import write_report
from trading_bot_lab.backtest.runner import BacktestSettings, run_backtest
from trading_bot_lab.backtest.trades import trades_of
from trading_bot_lab.config import ConfigError, load_lab_config
from trading_bot_lab.domain.market_bar import MarketBar, Timeframe
from trading_bot_lab.market_data.calendar import UsEquityCalendar
from trading_bot_lab.market_data.store import StoreError, load_bars
from trading_bot_lab.market_data.watchlist import Watchlist, WatchlistError, load_watchlist
from trading_bot_lab.risk.costs import cost_estimate
from trading_bot_lab.risk.limits import RiskLimits, RiskLimitsError
from trading_bot_lab.risk.policy import short_availability
from trading_bot_lab.strategies.config import load_lower_high_short_config
from trading_bot_lab.strategies.lower_high_short import LowerHighShort

EXIT_OK = 0
EXIT_FAILED = 1
FEED = "SIP"


class BacktestInputError(ValueError):
    """The inputs cannot produce a trustworthy run; nothing is written."""


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m trading_bot_lab.backtest")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--watchlist", type=Path, required=True)
    parser.add_argument("--strategy", type=Path, required=True)
    parser.add_argument("--commit", required=True, help="code commit, passed in by make")
    parser.add_argument("--config-dir", type=Path, default=Path("config"))
    parser.add_argument("--store", type=Path, default=Path("data/store"))
    parser.add_argument("--out", type=Path, default=Path("reports/backtests"))
    args = parser.parse_args(argv)
    try:
        summary = run(
            run_id=args.run_id,
            watchlist_path=args.watchlist,
            strategy_path=args.strategy,
            commit=args.commit,
            config_dir=args.config_dir,
            store=args.store,
            out_dir=args.out / args.run_id,
        )
    except (
        BacktestInputError,
        ConfigError,
        FileExistsError,
        RiskLimitsError,
        StoreError,
        WatchlistError,
    ) as error:
        print(f"FAILED: {error}", file=sys.stderr)
        return EXIT_FAILED
    print(summary)
    return EXIT_OK


def run(
    *,
    run_id: str,
    watchlist_path: Path,
    strategy_path: Path,
    commit: str,
    config_dir: Path,
    store: Path,
    out_dir: Path,
) -> str:
    lab = load_lab_config(config_dir)
    strategy_config = load_lower_high_short_config(strategy_path)
    calendar = UsEquityCalendar()
    watchlist = load_watchlist(watchlist_path, calendar=calendar)
    bars, fingerprint, missing = _load_universe(watchlist, store, calendar)

    participation = lab.backtest.costs.max_volume_participation_pct
    if participation is None:
        raise BacktestInputError("costs.max_volume_participation_pct is unknown")
    initial_equity = lab.risk.initial_equity
    settings = BacktestSettings(
        run_id=run_id,
        initial_equity=initial_equity,
        limits=RiskLimits.from_config(lab.risk),
        costs=cost_estimate(lab.backtest.costs),
        participation_pct=participation,
        short_availability=short_availability(lab.backtest.short),
    )
    strategy = LowerHighShort(strategy_config, watchlist.is_eligible)
    result = run_backtest(bars, strategy, settings, calendar)
    book = trades_of(result, bars)
    metrics = compute_metrics(
        book.closed,
        equity=result.equity,
        initial_equity=initial_equity,
        entries=entry_stats(result),
    )
    manifest = build_manifest(
        run_id=run_id,
        strategy_id=strategy.strategy_id,
        strategy_version=strategy.version,
        risk=lab.risk,
        backtest=lab.backtest,
        dataset_fingerprint=fingerprint,
        code_commit=commit,
    )
    write_report(
        out_dir,
        manifest=manifest,
        metrics=metrics,
        book=book,
        result=result,
        initial_equity=initial_equity,
    )
    return _summary(out_dir, len(bars), metrics.closed_trades, len(book.open), metrics.net, missing)


def _load_universe(
    watchlist: Watchlist, store: Path, calendar: UsEquityCalendar
) -> tuple[list[MarketBar], str, list[str]]:
    """Stored 1-minute SIP bars of every watchlist symbol-day; missing days are reported (D6)."""
    bars: list[MarketBar] = []
    fingerprints: list[str] = []
    missing: list[str] = []
    for day in sorted({entry.trading_day for entry in watchlist.entries}):
        for symbol in watchlist.symbols_for(day):
            loaded = load_bars(
                store,
                symbol=symbol,
                timeframe=Timeframe.ONE_MINUTE,
                feed=FEED,
                first_day=day,
                last_day=day,
                calendar=calendar,
            )
            if loaded.missing_days:
                missing.append(f"{symbol} {day.isoformat()}")
                continue
            bars.extend(loaded.bars)
            fingerprints.append(loaded.fingerprint)
    if not bars:
        raise BacktestInputError("no stored bars for any watchlist symbol-day")
    combined = "\n".join([*sorted(fingerprints), f"watchlist {watchlist.sha256}"])
    return bars, hashlib.sha256(combined.encode()).hexdigest(), missing


def _summary(
    out_dir: Path, bars: int, closed: int, still_open: int, net: Decimal, missing: list[str]
) -> str:
    lines = [
        f"report: {out_dir}",
        f"bars: {bars}, closed trades: {closed}, open at the end: {still_open}, net: {net}",
    ]
    if missing:
        lines.append("missing: " + ", ".join(missing))
    return "\n".join(lines)
