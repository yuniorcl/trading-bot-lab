"""Read model of the report folders (change dashboard-readonly, D1-D3). No Streamlit here.

A folder that cannot be trusted is listed as INCOMPLETE with the reason, never with figures.
"""

import csv
import io
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from pathlib import Path

from trading_bot_lab.market_data.calendar import NEW_YORK

RUN_KINDS = ("backtests", "replays", "lab")
REQUIRED = ("manifest.json", "metrics.json")


class RunStatus(StrEnum):
    OK = "OK"
    INCOMPLETE = "INCOMPLETE"


class ReportFileError(ValueError):
    """A report file is missing a column or holds a value that does not parse."""


@dataclass(frozen=True, slots=True)
class RunSummary:
    kind: str
    run_id: str
    path: Path
    status: RunStatus
    reason: str
    manifest: Mapping[str, object]
    strategy_id: str | None = None
    strategy_version: str | None = None
    certified: bool | None = None
    not_certified_reasons: tuple[str, ...] = ()
    closed_trades: int | None = None
    net: Decimal | None = None
    profit_factor: Decimal | None = None
    max_drawdown: Decimal | None = None
    entries_proposed: int | None = None


@dataclass(frozen=True, slots=True)
class OrderRow:
    client_order_id: str
    symbol: str
    purpose: str
    side: str
    order_type: str
    quantity: int
    filled_quantity: int
    limit_price: Decimal | None
    stop_price: Decimal | None
    stop_loss: Decimal | None
    status: str
    submitted_at: datetime
    ended_at: datetime | None
    origin: str
    strategy_id: str | None


@dataclass(frozen=True, slots=True)
class FillRow:
    fill_id: str
    client_order_id: str
    symbol: str
    side: str
    quantity: int
    price: Decimal
    fees: Decimal
    filled_at: datetime


@dataclass(frozen=True, slots=True)
class EquityRow:
    at: datetime
    realized_net: Decimal
    unrealized: Decimal
    equity: Decimal


@dataclass(frozen=True, slots=True)
class RunDetail:
    summary: RunSummary
    metrics: Mapping[str, object]
    trades: tuple[Mapping[str, str], ...]
    fills: tuple[FillRow, ...]
    orders: tuple[OrderRow, ...] | None
    equity: tuple[EquityRow, ...]

    @property
    def symbol_days(self) -> tuple[tuple[str, date], ...]:
        """Symbol and New York day of every order or fill, sorted."""
        events = [(f.symbol, f.filled_at) for f in self.fills]
        events += [(o.symbol, o.submitted_at) for o in self.orders or ()]
        return tuple(sorted({(s, at.astimezone(NEW_YORK).date()) for s, at in events}))


def list_runs(reports_root: Path) -> tuple[RunSummary, ...]:
    runs: list[RunSummary] = []
    for kind in RUN_KINDS:
        folder = reports_root / kind
        if not folder.is_dir():
            continue
        runs += [summarize(path, kind) for path in sorted(folder.iterdir()) if path.is_dir()]
    return tuple(runs)


def summarize(path: Path, kind: str) -> RunSummary:
    missing = [name for name in REQUIRED if not (path / name).is_file()]
    if missing:
        return _incomplete(path, kind, f"{missing[0]} missing")
    try:
        manifest = _json(path / "manifest.json")
        metrics = _json(path / "metrics.json")
        entries = metrics.get("entries")
        return RunSummary(
            kind=kind,
            run_id=path.name,
            path=path,
            status=RunStatus.OK,
            reason="",
            manifest=manifest,
            strategy_id=str(manifest["strategy_id"]),
            strategy_version=str(manifest["strategy_version"]),
            certified=bool(manifest["certified"]),
            not_certified_reasons=tuple(str(r) for r in _list(manifest["not_certified_reasons"])),
            closed_trades=int(str(metrics["closed_trades"])),
            net=_decimal(metrics["net"]),
            profit_factor=_optional_decimal(metrics["profit_factor"]),
            max_drawdown=_decimal(metrics["max_drawdown"]),
            entries_proposed=int(str(entries["proposed"])) if isinstance(entries, dict) else None,
        )
    except (OSError, ValueError, KeyError, TypeError, InvalidOperation) as error:
        return _incomplete(path, kind, f"unreadable report: {error}")


def load_run(path: Path, kind: str = "backtests") -> RunDetail:
    summary = summarize(path, kind)
    if summary.status is RunStatus.INCOMPLETE:
        return RunDetail(summary, {}, (), (), None, ())
    orders_path = path / "orders.csv"
    return RunDetail(
        summary=summary,
        metrics=_json(path / "metrics.json"),
        trades=tuple(_csv(path / "trades.csv", dict)),
        fills=tuple(_csv(path / "fills.csv", fill_record)),
        orders=tuple(_csv(orders_path, order_record)) if orders_path.is_file() else None,
        equity=tuple(_csv(path / "equity.csv", equity_record)),
    )


def manifest_differences(manifests: Sequence[Mapping[str, object]]) -> list[str]:
    """Manifest fields whose values are not the same in every given run, sorted."""
    keys = sorted({key for manifest in manifests for key in manifest})
    return [k for k in keys if len({json.dumps(m.get(k), sort_keys=True) for m in manifests}) > 1]


def _incomplete(path: Path, kind: str, reason: str) -> RunSummary:
    return RunSummary(kind, path.name, path, RunStatus.INCOMPLETE, reason, {})


def _json(path: Path) -> dict[str, object]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"{path.name} is not valid JSON ({error.msg})") from error
    if not isinstance(data, dict):
        raise ValueError(f"{path.name} is not a JSON object")
    return data


def _csv[RowT](path: Path, parse: Callable[[dict[str, str]], RowT]) -> list[RowT]:
    if not path.is_file():
        return []
    return parse_csv(path.name, path.read_text(encoding="utf-8"), parse)


def parse_csv[RowT](name: str, text: str, parse: Callable[[dict[str, str]], RowT]) -> list[RowT]:
    try:
        return [parse(row) for row in csv.DictReader(io.StringIO(text, newline=""))]
    except (KeyError, ValueError, InvalidOperation) as error:
        raise ReportFileError(f"{name}: {error}") from error


def fill_record(row: dict[str, str]) -> FillRow:
    return FillRow(
        fill_id=row["fill_id"],
        client_order_id=row["client_order_id"],
        symbol=row["symbol"],
        side=row["side"],
        quantity=int(row["quantity"]),
        price=Decimal(row["price"]),
        fees=Decimal(row["fees"]),
        filled_at=datetime.fromisoformat(row["filled_at"]),
    )


def order_record(row: dict[str, str]) -> OrderRow:
    return OrderRow(
        client_order_id=row["client_order_id"],
        symbol=row["symbol"],
        purpose=row["purpose"],
        side=row["side"],
        order_type=row["order_type"],
        quantity=int(row["quantity"]),
        filled_quantity=int(row["filled_quantity"]),
        limit_price=_optional_decimal(row["limit_price"]),
        stop_price=_optional_decimal(row["stop_price"]),
        stop_loss=_optional_decimal(row["stop_loss"]),
        status=row["status"],
        submitted_at=datetime.fromisoformat(row["submitted_at"]),
        ended_at=datetime.fromisoformat(row["ended_at"]) if row.get("ended_at") else None,
        origin=row["origin"],
        strategy_id=row["strategy_id"] or None,
    )


def equity_record(row: dict[str, str]) -> EquityRow:
    return EquityRow(
        at=datetime.fromisoformat(row["at"]),
        realized_net=Decimal(row["realized_net"]),
        unrealized=Decimal(row["unrealized"]),
        equity=Decimal(row["equity"]),
    )


def _decimal(value: object) -> Decimal:
    if not isinstance(value, str | int):
        raise TypeError(f"expected an exact number, got {value!r}")
    return Decimal(value)


def _optional_decimal(value: object) -> Decimal | None:
    return None if value in (None, "") else _decimal(value)


def _list(value: object) -> list[object]:
    if not isinstance(value, list):
        raise TypeError(f"expected a list, got {value!r}")
    return value
