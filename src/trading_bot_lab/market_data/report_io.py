"""Persist an import: report.json (deterministic) and quarantine.csv. Never overwrites."""

import csv
import dataclasses
import json
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from trading_bot_lab.market_data.coverage import ImportReport
from trading_bot_lab.market_data.csv_import import ImportResult

REPORT_FILE = "report.json"
QUARANTINE_FILE = "quarantine.csv"
QUARANTINE_HEADER = ("line", "reason", "raw")


def report_to_json(report: ImportReport) -> str:
    """Byte-stable JSON: sorted keys, exact values as strings, no wall-clock time."""
    data = _to_json(dataclasses.asdict(report))
    if not isinstance(data, dict):
        raise TypeError("report must serialise to a JSON object")
    delay = data.pop("availability_delay")
    data["availability_delay_seconds"] = delay
    return json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def write_import_report(result: ImportResult, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path = out_dir / REPORT_FILE
    quarantine_path = out_dir / QUARANTINE_FILE
    for path in (report_path, quarantine_path):
        if path.exists():
            raise FileExistsError(f"{path} already exists; refusing to overwrite")

    with report_path.open("x", encoding="utf-8") as handle:
        handle.write(report_to_json(result.report))
    with quarantine_path.open("x", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(QUARANTINE_HEADER)
        writer.writerows((row.line, row.reason, row.raw) for row in result.quarantined)


def _to_json(value: object) -> object:
    if isinstance(value, dict):
        return {str(key): _to_json(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_to_json(item) for item in value]
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, timedelta):
        return _seconds(value)
    if isinstance(value, Decimal):
        return str(value)
    if value is None or isinstance(value, str | int | bool):
        return value
    raise TypeError(f"unsupported value in report: {value!r}")


def _seconds(value: timedelta) -> str:
    seconds = Decimal(value.days * 86_400 + value.seconds) + Decimal(value.microseconds) / 10**6
    return str(seconds.normalize()) if seconds else "0"
