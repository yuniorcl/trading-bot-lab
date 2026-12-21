import csv
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tests.fixtures.bars import synthetic_bar
from tests.fixtures.csv import csv_row, write_csv
from trading_bot_lab.market_data.__main__ import main
from trading_bot_lab.market_data.calendar import UsEquityCalendar
from trading_bot_lab.market_data.csv_import import import_bar_csv
from trading_bot_lab.market_data.report_io import report_to_json, write_import_report

OPEN_0930 = datetime(2026, 3, 6, 14, 30, tzinfo=UTC)


def _rows(count: int) -> list[str]:
    return [csv_row(synthetic_bar(open_at=OPEN_0930 + timedelta(minutes=i))) for i in range(count)]


# --- Determinism ---------------------------------------------------------------------------


def test_should_produce_identical_result_and_report_when_importing_twice(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    path = write_csv(tmp_path, [*reversed(_rows(5)), "bad,row"])

    first = import_bar_csv(path, calendar=calendar)
    second = import_bar_csv(path, calendar=calendar)

    assert first == second
    assert report_to_json(first.report) == report_to_json(second.report)


def test_should_serialise_exact_values_as_strings_when_converting_report(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    result = import_bar_csv(write_csv(tmp_path, _rows(1)), calendar=calendar)

    data = json.loads(report_to_json(result.report))

    assert data["days"][0]["first_open_at"] == "2026-03-06T14:30:00+00:00"
    assert data["days"][0]["trading_day"] == "2026-03-06"
    assert data["availability_delay_seconds"] == "0"
    assert data["timeframe"] == "1m"


# --- Report files ---------------------------------------------------------------------------


def test_should_write_report_and_quarantine_when_output_directory_is_empty(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    result = import_bar_csv(write_csv(tmp_path, [*_rows(2), "bad,row"]), calendar=calendar)
    out_dir = tmp_path / "out"

    write_import_report(result, out_dir)

    assert json.loads((out_dir / "report.json").read_text())["rows_quarantined"] == 1
    with (out_dir / "quarantine.csv").open(newline="", encoding="utf-8") as handle:
        quarantine = list(csv.reader(handle))
    assert quarantine[0] == ["line", "reason", "raw"]
    assert len(quarantine) == 2
    assert quarantine[1][0] == "4"
    assert quarantine[1][2] == "bad,row"


def test_should_refuse_to_overwrite_when_report_already_exists(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    result = import_bar_csv(write_csv(tmp_path, _rows(1)), calendar=calendar)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    (out_dir / "report.json").write_text("existing", encoding="utf-8")

    with pytest.raises(FileExistsError):
        write_import_report(result, out_dir)

    assert (out_dir / "report.json").read_text(encoding="utf-8") == "existing"
    assert not (out_dir / "quarantine.csv").exists()


# --- CLI -------------------------------------------------------------------------------------


def test_should_exit_zero_when_nothing_is_quarantined(tmp_path: Path) -> None:
    path = write_csv(tmp_path, _rows(2))

    assert main([str(path), "--out", str(tmp_path / "out")]) == 0
    assert (tmp_path / "out" / "report.json").exists()


def test_should_exit_two_and_write_outputs_when_rows_are_quarantined(tmp_path: Path) -> None:
    path = write_csv(tmp_path, [*_rows(2), "bad,row"])

    assert main([str(path), "--out", str(tmp_path / "out")]) == 2
    assert (tmp_path / "out" / "quarantine.csv").exists()


def test_should_exit_one_and_write_nothing_when_file_is_rejected(tmp_path: Path) -> None:
    path = write_csv(tmp_path, _rows(1), header="wrong,header")

    assert main([str(path), "--out", str(tmp_path / "out")]) == 1
    assert not (tmp_path / "out").exists()
