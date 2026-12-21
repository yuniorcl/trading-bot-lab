from datetime import UTC, datetime
from pathlib import Path

import pytest

from tests.fixtures.alpaca import FAKE_ENV, ScriptedTransport, bar_json, ok, page_body
from trading_bot_lab.domain.market_bar import Timeframe
from trading_bot_lab.market_data.alpaca.__main__ import main
from trading_bot_lab.market_data.alpaca.client import BarRequest, credentials_from_env
from trading_bot_lab.market_data.alpaca.download import download_bars

FETCH_ARGS = [
    "fetch",
    "--symbols",
    "ABCD",
    "--timeframe",
    "1m",
    "--start",
    "2026-03-06T13:00:00Z",
    "--end",
    "2026-03-06T21:00:00Z",
]


def _raw(tmp_path: Path, *bars: str) -> Path:
    out_dir = tmp_path / "raw"
    download_bars(
        BarRequest(
            symbols=("ABCD",),
            timeframe=Timeframe.ONE_MINUTE,
            start=datetime(2026, 3, 6, 13, 0, tzinfo=UTC),
            end=datetime(2026, 3, 6, 21, 0, tzinfo=UTC),
        ),
        credentials_from_env(FAKE_ENV),
        ScriptedTransport([ok(page_body({"ABCD": list(bars)}, None))]),
        out_dir,
        sleep=lambda _seconds: None,
        now=lambda: datetime(2026, 12, 21, tzinfo=UTC),
    )
    return out_dir


def test_should_exit_zero_when_conversion_is_clean(tmp_path: Path) -> None:
    raw_dir = _raw(tmp_path, bar_json("2026-03-06T14:30:00Z"))

    assert main(["convert", "--raw", str(raw_dir), "--out", str(tmp_path / "out")]) == 0
    assert (tmp_path / "out" / "raw.csv").exists()


def test_should_exit_two_when_rows_are_quarantined(tmp_path: Path) -> None:
    raw_dir = _raw(tmp_path, bar_json("2026-03-06T14:30:00Z", h="2.0"))

    assert main(["convert", "--raw", str(raw_dir), "--out", str(tmp_path / "out")]) == 2


def test_should_exit_one_when_conversion_is_refused(tmp_path: Path) -> None:
    raw_dir = _raw(tmp_path, bar_json("2026-03-06T14:30:00Z", v="1.5"))

    assert main(["convert", "--raw", str(raw_dir), "--out", str(tmp_path / "out")]) == 1


def test_should_exit_one_without_request_when_credentials_are_missing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    transport = ScriptedTransport([])

    code = main([*FETCH_ARGS, "--out", str(tmp_path / "raw")], environ={}, transport=transport)

    assert code == 1
    assert transport.requests == []
    assert "ALPACA_DATA_API_KEY_ID" in capsys.readouterr().err
    assert not (tmp_path / "raw").exists()


def test_should_store_download_when_fetch_succeeds(tmp_path: Path) -> None:
    transport = ScriptedTransport([ok(page_body({"ABCD": []}, None))])

    code = main(
        [*FETCH_ARGS, "--out", str(tmp_path / "raw")], environ=FAKE_ENV, transport=transport
    )

    assert code == 0
    assert (tmp_path / "raw" / "manifest.json").exists()


def test_should_exit_one_when_start_has_no_zone(tmp_path: Path) -> None:
    args = [*FETCH_ARGS, "--out", str(tmp_path / "raw")]
    args[args.index("2026-03-06T13:00:00Z")] = "2026-03-06T13:00:00"

    assert main(args, environ=FAKE_ENV, transport=ScriptedTransport([])) == 1
