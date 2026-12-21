from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from tests.fixtures.bars import synthetic_bar
from tests.fixtures.csv import csv_row, write_csv
from trading_bot_lab.market_data.store_cli import main

FRI_0930 = datetime(2026, 3, 6, 14, 30, tzinfo=UTC)


def _rows(count: int, close: Decimal = Decimal("2.20")) -> list[str]:
    return [
        csv_row(synthetic_bar(open_at=FRI_0930 + timedelta(minutes=i), close=close))
        for i in range(count)
    ]


def test_should_exit_zero_when_partitions_are_new_or_unchanged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    csv_path = write_csv(tmp_path, _rows(2))
    args = ["ingest", str(csv_path), "--store", str(tmp_path / "store")]

    assert main(args) == 0
    assert main(args) == 0
    assert "1 unchanged" in capsys.readouterr().out


def test_should_exit_one_when_file_is_rejected(tmp_path: Path) -> None:
    csv_path = write_csv(tmp_path, _rows(1), header="wrong,header")

    assert main(["ingest", str(csv_path), "--store", str(tmp_path / "store")]) == 1


def test_should_exit_one_when_partition_conflicts(tmp_path: Path) -> None:
    store = str(tmp_path / "store")
    main(["ingest", str(write_csv(tmp_path, _rows(2), name="a.csv")), "--store", store])

    conflicting = write_csv(tmp_path, _rows(2, close=Decimal("2.15")), name="b.csv")

    assert main(["ingest", str(conflicting), "--store", store]) == 1


def test_should_exit_one_when_file_does_not_exist(tmp_path: Path) -> None:
    assert main(["ingest", str(tmp_path / "nope.csv"), "--store", str(tmp_path / "s")]) == 1
