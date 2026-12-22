"""Strategy lab (change strategy-lab, ADR-012): run Lower High SHORT on one stored symbol-day
with overridden parameters, in-process, exactly as `make backtest` would. No Streamlit here.

Nothing is written unless `save_lab_run` is called.
"""

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, fields
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path

from pydantic import ValidationError

from trading_bot_lab.backtest.cli import FEED, load_settings
from trading_bot_lab.backtest.manifest import RunManifest, build_manifest
from trading_bot_lab.backtest.metrics import Metrics, compute_metrics, entry_stats
from trading_bot_lab.backtest.premarket import premarket_reasons
from trading_bot_lab.backtest.report import csv_contents, write_report
from trading_bot_lab.backtest.runner import BacktestResult, BacktestSettings, run_backtest
from trading_bot_lab.backtest.trades import TradeBook, trades_of
from trading_bot_lab.dashboard.runs import (
    EquityRow,
    FillRow,
    OrderRow,
    equity_record,
    fill_record,
    order_record,
    parse_csv,
)
from trading_bot_lab.domain.market_bar import MarketBar, Timeframe
from trading_bot_lab.domain.trading import Decision
from trading_bot_lab.market_data.calendar import NEW_YORK, MarketSession, UsEquityCalendar
from trading_bot_lab.market_data.store import load_bars
from trading_bot_lab.strategies.config import LowerHighShortConfig, load_lower_high_short_config
from trading_bot_lab.strategies.lower_high_short import LowerHighShort

LAB_UNIVERSE_REASON = "universe chosen in the lab, not point-in-time"
INCOMPLETE_BELOW = 300
LAB_KIND = "lab"


class LabParameterError(ValueError):
    """The overridden parameters do not make a valid strategy config; nothing runs."""


@dataclass(frozen=True, slots=True)
class DayCoverage:
    symbol: str
    day: date
    regular_bars: int
    expected_bars: int

    @property
    def incomplete(self) -> bool:
        return self.regular_bars < INCOMPLETE_BELOW

    @property
    def label(self) -> str:
        return f"{self.symbol} {self.day.isoformat()} · {self.regular_bars}/{self.expected_bars}"


@dataclass(frozen=True, slots=True)
class LabParameters:
    """The editable part of the Lower High SHORT config."""

    swing_confirmation_bars: int
    stop_offset: Decimal
    min_price: Decimal
    max_price: Decimal
    below_vwap: bool
    entry_start: time
    entry_end: time
    time_exit: time
    target_r: tuple[Decimal, ...]
    premarket: bool = False  # ADR-014: simulate 04:00-09:30 ET with premarket execution

    @classmethod
    def from_config(cls, config: LowerHighShortConfig) -> "LabParameters":
        return cls(
            swing_confirmation_bars=config.rule_parameters.swing_confirmation_bars,
            stop_offset=config.rule_parameters.stop_offset,
            min_price=config.filters.min_price,
            max_price=config.filters.max_price,
            below_vwap=config.filters.below_vwap,
            entry_start=config.entry_window.start_et,
            entry_end=config.entry_window.end_et,
            time_exit=config.exits.time_exit_et,
            target_r=tuple(target.r_multiple for target in config.exits.targets),
            premarket=config.premarket,
        )


@dataclass(frozen=True, slots=True)
class LabRun:
    run_id: str
    symbol: str
    day: date
    parameters: LabParameters
    bars: tuple[MarketBar, ...]
    result: BacktestResult
    book: TradeBook
    metrics: Metrics
    manifest: RunManifest
    settings: BacktestSettings
    fills: tuple[FillRow, ...]
    orders: tuple[OrderRow, ...]
    equity: tuple[EquityRow, ...]
    rejections: tuple[str, ...]


def available_days(
    store: Path, calendar: UsEquityCalendar | None = None
) -> tuple[DayCoverage, ...]:
    """Stored 1-minute SIP symbol-days, with their regular-session bar counts."""
    session_calendar = calendar or UsEquityCalendar()
    root = store / "bars" / f"feed={FEED}" / f"timeframe={Timeframe.ONE_MINUTE.value}"
    days: list[DayCoverage] = []
    for partition in sorted(root.glob("symbol=*/date=*")):
        symbol = partition.parent.name.removeprefix("symbol=")
        day = date.fromisoformat(partition.name.removeprefix("date="))
        hours = session_calendar.regular_hours(day)
        if hours is None:
            continue
        bars = _bars(store, symbol, day, session_calendar)
        regular = sum(
            1 for b in bars if session_calendar.session_at(b.open_at) is MarketSession.REGULAR
        )
        expected = int((hours.close_at - hours.open_at).total_seconds() // 60)
        days.append(DayCoverage(symbol, day, regular, expected))
    return tuple(days)


def apply(config: LowerHighShortConfig, parameters: LabParameters) -> LowerHighShortConfig:
    """The config with the overrides, validated exactly like the YAML (D1)."""
    if len(parameters.target_r) != len(config.exits.targets):
        raise LabParameterError(f"expected {len(config.exits.targets)} target R multiples")
    data = config.model_dump()
    data["rule_parameters"].update(
        swing_confirmation_bars=parameters.swing_confirmation_bars,
        stop_offset=parameters.stop_offset,
    )
    data["filters"].update(
        min_price=parameters.min_price,
        max_price=parameters.max_price,
        below_vwap=parameters.below_vwap,
    )
    data["premarket"] = parameters.premarket
    data["entry_window"].update(start_et=parameters.entry_start, end_et=parameters.entry_end)
    data["exits"]["time_exit_et"] = parameters.time_exit
    for target, r_multiple in zip(data["exits"]["targets"], parameters.target_r, strict=True):
        target["r_multiple"] = r_multiple
    try:
        return LowerHighShortConfig.model_validate(data)
    except ValidationError as error:
        raise LabParameterError(_message(error)) from error


def run_lab(
    *,
    store: Path,
    config_dir: Path,
    strategy_path: Path,
    symbol: str,
    day: date,
    parameters: LabParameters,
    commit: str,
    calendar: UsEquityCalendar | None = None,
) -> LabRun:
    session_calendar = calendar or UsEquityCalendar()
    config = apply(load_lower_high_short_config(strategy_path), parameters)
    strategy_config = config.model_dump(mode="json")
    run_id = f"lab-{symbol}-{day.isoformat()}-{_short_hash(strategy_config)}"
    lab_config, settings = load_settings(
        run_id=run_id, config_dir=config_dir, premarket=config.premarket
    )
    loaded = load_bars(store, symbol=symbol, timeframe=Timeframe.ONE_MINUTE, feed=FEED,
                       first_day=day, last_day=day, calendar=session_calendar)  # fmt: skip
    bars = loaded.bars

    # Only the chosen symbol-day is loaded, so every bar is in the universe (D3).
    strategy = LowerHighShort(config, _whole_day)
    result = run_backtest(bars, strategy, settings, session_calendar)
    book = trades_of(result, bars)
    metrics = compute_metrics(book.closed, equity=result.equity,
                              initial_equity=settings.initial_equity,
                              entries=entry_stats(result))  # fmt: skip
    manifest = build_manifest(
        run_id=run_id,
        strategy_id=strategy.strategy_id,
        strategy_version=strategy.version,
        risk=lab_config.risk,
        backtest=lab_config.backtest,
        dataset_fingerprint=loaded.fingerprint,
        code_commit=commit,
        strategy_config=strategy_config,
        extra_reasons=(LAB_UNIVERSE_REASON, *premarket_reasons(settings.premarket)),
    )
    files = csv_contents(book=book, result=result, initial_equity=settings.initial_equity)
    return LabRun(
        run_id=run_id,
        symbol=symbol,
        day=day,
        parameters=parameters,
        bars=bars,
        result=result,
        book=book,
        metrics=metrics,
        manifest=manifest,
        settings=settings,
        fills=tuple(parse_csv("fills.csv", files["fills.csv"], fill_record)),
        orders=tuple(parse_csv("orders.csv", files["orders.csv"], order_record)),
        equity=tuple(parse_csv("equity.csv", files["equity.csv"], equity_record)),
        rejections=tuple(
            f"{a.decision.decided_at.astimezone(NEW_YORK):%H:%M} " + "; ".join(a.decision.reasons)
            for a in result.assessments
            if a.decision.decision is Decision.REJECT
        ),
    )


def parameter_differences(first: LabParameters, second: LabParameters) -> list[str]:
    return [
        f.name for f in fields(LabParameters) if getattr(first, f.name) != getattr(second, f.name)
    ]


def save_lab_run(run: LabRun, reports_root: Path) -> Path:
    """Write the run's report under `reports/lab/<run_id>/`; never overwrites (D5)."""
    out_dir = reports_root / LAB_KIND / run.run_id
    write_report(out_dir, manifest=run.manifest, metrics=run.metrics, book=run.book,
                 result=run.result, initial_equity=run.settings.initial_equity)  # fmt: skip
    return out_dir


def _whole_day(symbol: str, instant: datetime) -> bool:
    return True


def _bars(store: Path, symbol: str, day: date, calendar: UsEquityCalendar) -> tuple[MarketBar, ...]:
    return load_bars(store, symbol=symbol, timeframe=Timeframe.ONE_MINUTE, feed=FEED,
                     first_day=day, last_day=day, calendar=calendar).bars  # fmt: skip


def _short_hash(data: Mapping[str, object]) -> str:
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()[:8]


def _message(error: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(str(p) for p in e['loc']) or 'config'}: {e['msg']}" for e in error.errors()
    )
