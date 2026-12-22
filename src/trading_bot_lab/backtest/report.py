"""Report files of a backtest run: byte-stable, never overwritten (D7)."""

import csv
import dataclasses
import io
import json
from collections.abc import Iterable, Sequence
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from pathlib import Path

from trading_bot_lab.backtest.manifest import RunManifest
from trading_bot_lab.backtest.metrics import Metrics
from trading_bot_lab.backtest.runner import BacktestResult
from trading_bot_lab.backtest.trades import TradeBook

REPORT_FILES = (
    "manifest.json",
    "metrics.json",
    "trades.csv",
    "fills.csv",
    "orders.csv",
    "equity.csv",
    "summary.md",
)
TRADE_HEADER = (
    "status", "symbol", "direction", "entered_at", "exited_at", "quantity", "held",
    "average_entry", "average_exit", "gross", "fees", "net", "initial_risk", "r_multiple",
    "mae", "mfe",
)  # fmt: skip
FILL_HEADER = (
    "fill_id", "client_order_id", "symbol", "side", "quantity", "price", "fees", "filled_at"
)  # fmt: skip
ORDER_HEADER = (
    "client_order_id", "symbol", "purpose", "side", "order_type", "quantity", "filled_quantity",
    "limit_price", "stop_price", "stop_loss", "status", "submitted_at", "ended_at", "origin",
    "strategy_id",
)  # fmt: skip
EQUITY_HEADER = ("at", "realized_net", "unrealized", "equity")
EXCURSION_NOTE = (
    "MAE/MFE are approximate: they use the high and low of the bars of the trade, including "
    "the entry and exit bars, whose order of prices within the bar is unknown."
)


def write_report(
    out_dir: Path,
    *,
    manifest: RunManifest,
    metrics: Metrics,
    book: TradeBook,
    result: BacktestResult,
    initial_equity: Decimal,
) -> None:
    contents = {
        "manifest.json": _json(manifest),
        "metrics.json": _json(metrics),
        **csv_contents(book=book, result=result, initial_equity=initial_equity),
        "summary.md": _summary(manifest, metrics, book),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    existing = [name for name in REPORT_FILES if (out_dir / name).exists()]
    if existing:
        raise FileExistsError(f"{out_dir}: {', '.join(existing)} already exist; nothing written")
    for name in REPORT_FILES:
        with (out_dir / name).open("x", encoding="utf-8", newline="") as handle:
            handle.write(contents[name])


def csv_contents(
    *, book: TradeBook, result: BacktestResult, initial_equity: Decimal
) -> dict[str, str]:
    """The CSV files of a run, as text: what is saved, and what the lab shows before saving."""
    return {
        "trades.csv": _csv(TRADE_HEADER, _trade_rows(book)),
        "fills.csv": _csv(FILL_HEADER, _fill_rows(result)),
        "orders.csv": _csv(ORDER_HEADER, _order_rows(result)),
        "equity.csv": _csv(EQUITY_HEADER, _equity_rows(result, initial_equity)),
    }


def _trade_rows(book: TradeBook) -> Iterable[Sequence[object]]:
    for t in book.closed:
        yield ("closed", t.symbol, t.direction, t.entered_at, t.exited_at, t.quantity, 0,
               t.average_entry, t.average_exit, t.gross, t.fees, t.net, t.initial_risk,
               t.r_multiple, t.mae, t.mfe)  # fmt: skip
    for o in book.open:
        yield ("open", o.symbol, o.direction, o.entered_at, None, o.quantity, o.held,
               o.average_entry, None, None, o.fees, None, None, None, None, None)  # fmt: skip


def _fill_rows(result: BacktestResult) -> Iterable[Sequence[object]]:
    for f in result.fills:
        yield (f.fill_id, f.client_order_id, f.symbol, f.side, f.quantity, f.price,
               f.commission, f.filled_at)  # fmt: skip


def _order_rows(result: BacktestResult) -> Iterable[Sequence[object]]:
    for o in result.orders:
        i = o.intent
        yield (o.client_order_id, i.symbol, i.purpose, i.side, i.order_type, o.quantity,
               o.filled_quantity, i.limit_price, i.stop_price, i.stop_loss, o.status,
               o.submitted_at, result.ended_at.get(o.client_order_id), i.origin.kind,
               i.origin.strategy_id)  # fmt: skip


def _equity_rows(result: BacktestResult, initial_equity: Decimal) -> Iterable[Sequence[object]]:
    for p in result.equity:
        yield (p.at, p.realized_net, p.unrealized, initial_equity + p.realized_net + p.unrealized)


def _summary(manifest: RunManifest, metrics: Metrics, book: TradeBook) -> str:
    status = (
        "certified"
        if manifest.certified
        else "not certified: " + "; ".join(manifest.not_certified_reasons)
    )
    rows = [
        ("Closed trades", metrics.closed_trades),
        ("Winners / losers / break-even", f"{metrics.winners} / {metrics.losers} / "
                                          f"{metrics.breakeven}"),
        ("Open at the end", len(book.open)),
        ("Gross P&L", metrics.gross),
        ("Fees", metrics.fees),
        ("Net P&L", metrics.net),
        ("Win rate", metrics.win_rate),
        ("Profit factor", metrics.profit_factor),
        ("Expectancy (USD)", metrics.expectancy),
        ("Expectancy (R)", metrics.expectancy_r),
        ("Average winner", metrics.average_winner),
        ("Average loser", metrics.average_loser),
        ("Max drawdown (USD)", metrics.max_drawdown),
        ("Max drawdown (%)", metrics.max_drawdown_pct),
        ("Entries proposed / rejected / filled", f"{metrics.entries.proposed} / "
                                                 f"{metrics.entries.rejected} / "
                                                 f"{metrics.entries.filled}"),
        ("Turnover", metrics.turnover),
    ]  # fmt: skip
    lines = [
        f"# Backtest {manifest.run_id}",
        "",
        f"Strategy `{manifest.strategy_id}` {manifest.strategy_version}. Run {status}.",
        f"Dataset `{manifest.dataset_fingerprint}`, config `{manifest.config_hash}`, "
        f"commit `{manifest.code_commit}`, seed {manifest.seed}.",
        "",
        "| Metric | Value |",
        "|---|---|",
        *(f"| {name} | {_text(value)} |" for name, value in rows),
        "",
        "n/a: the figure has no denominator (for example, no losing trades).",
        EXCURSION_NOTE,
        "A backtest is not a promise of results.",
        "",
    ]
    return "\n".join(lines)


def _text(value: object) -> str:
    return "n/a" if value is None else str(_plain(value))


def _csv(header: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(header)
    writer.writerows([("" if v is None else _plain(v)) for v in row] for row in rows)
    return buffer.getvalue()


def _json(value: object) -> str:
    if not dataclasses.is_dataclass(value) or isinstance(value, type):
        raise TypeError("report JSON is built from a dataclass")
    return json.dumps(_plain(dataclasses.asdict(value)), sort_keys=True, indent=2,
                      ensure_ascii=False) + "\n"  # fmt: skip


def _plain(value: object) -> object:
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(item) for item in value]
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if value is None or isinstance(value, str | int | bool):
        return value
    raise TypeError(f"unsupported value in report: {value!r}")
