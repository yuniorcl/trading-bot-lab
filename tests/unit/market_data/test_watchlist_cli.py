from pathlib import Path

import pytest

from trading_bot_lab.market_data.watchlist_cli import main

HEADER = "trading_day,symbol,selected_at_utc,source,float_shares,float_as_of,float_source,note"


def _write(tmp_path: Path, *rows: str) -> Path:
    path = tmp_path / "watchlist.csv"
    path.write_text("\n".join([HEADER, *rows]) + "\n", encoding="utf-8")
    return path


def test_should_print_summary_and_exit_zero_when_valid(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _write(
        tmp_path,
        "2026-12-18,CSBR,2026-12-18T14:45:00Z,manual-scanner,4200000,2026-12-17,broker,",
        "2026-12-18,ABCD,2026-12-18T12:10:00Z,manual-scanner,,,,",
        "2026-12-17,ABCD,2026-12-17T12:10:00Z,manual-scanner,,,,",
    )

    assert main([str(path)]) == 0

    out = capsys.readouterr().out
    assert "3 entries" in out
    assert "2 trading days" in out
    assert "2 symbols" in out
    assert "1 with known float" in out


def test_should_print_problems_and_exit_one_when_rejected(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _write(tmp_path, "2026-12-18,CSBR,2026-12-19T15:00:00Z,manual-scanner,,,,")

    assert main([str(path)]) == 1

    err = capsys.readouterr().err
    assert "line 2" in err
    assert "hindsight" in err


def test_should_exit_one_when_file_is_missing(tmp_path: Path) -> None:
    assert main([str(tmp_path / "nope.csv")]) == 1
