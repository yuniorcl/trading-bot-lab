import json
from pathlib import Path

from tests.fixtures.csv import csv_row, write_csv
from trading_bot_lab.backtest.cli import main
from trading_bot_lab.market_data.store import ingest_csv

from ..strategies.test_lower_high_short import PATTERN, _bars

REPOSITORY = Path(__file__).resolve().parents[3]
WATCHLIST_HEADER = (
    "trading_day,symbol,selected_at_utc,source,float_shares,float_as_of,float_source,note"
)


def _store(tmp_path: Path) -> Path:
    rows = [csv_row(b, feed="SIP") for b in _bars([*PATTERN, ("5.45", "5.50", "5.30", "5.35")])]
    source = tmp_path / "csv"
    source.mkdir()
    store = tmp_path / "store"
    ingest_csv(write_csv(source, rows), store)
    return store


def _watchlist(tmp_path: Path, *rows: str, name: str = "watchlist.csv") -> Path:
    path = tmp_path / name
    path.write_text("\n".join([WATCHLIST_HEADER, *rows]) + "\n")
    return path


def _run(tmp_path: Path, watchlist: Path, run_id: str = "smoke") -> int:
    return main([
        "--run-id", run_id,
        "--watchlist", str(watchlist),
        "--strategy", str(REPOSITORY / "config/strategies/lower-high-short.yaml"),
        "--config-dir", str(REPOSITORY / "config"),
        "--store", str(tmp_path / "store" if (tmp_path / "store").exists() else _store(tmp_path)),
        "--out", str(tmp_path / "reports"),
        "--commit", "abc1234",
    ])  # fmt: skip


def test_should_run_the_strategy_and_write_the_report(tmp_path: Path) -> None:
    watchlist = _watchlist(
        tmp_path, "2026-12-18,CSBR,2026-12-18T14:00:00Z,manual-scanner,,,,premarket pick"
    )

    assert _run(tmp_path, watchlist) == 0

    out = tmp_path / "reports" / "smoke"
    assert sorted(p.name for p in out.iterdir()) == sorted(
        [
            "manifest.json",
            "metrics.json",
            "trades.csv",
            "fills.csv",
            "orders.csv",
            "equity.csv",
            "summary.md",
        ]
    )
    manifest = json.loads((out / "manifest.json").read_text())
    assert (manifest["strategy_id"], manifest["strategy_version"]) == ("lower_high_short", "0.1.0")
    assert (manifest["code_commit"], manifest["certified"]) == ("abc1234", False)
    metrics = json.loads((out / "metrics.json").read_text())
    assert metrics["entries"]["proposed"] == 1
    fills = (out / "fills.csv").read_text().splitlines()
    assert fills[1].split(",")[3] == "SELL"  # the short entry filled on the bar after the trigger


def test_should_report_a_missing_day_and_go_on(tmp_path: Path, capsys: object) -> None:
    watchlist = _watchlist(
        tmp_path,
        "2026-12-18,CSBR,2026-12-18T14:00:00Z,manual-scanner,,,,in the store",
        "2026-12-18,ABCD,2026-12-18T14:00:00Z,manual-scanner,,,,not in the store",
    )

    assert _run(tmp_path, watchlist) == 0

    assert "missing: ABCD 2026-12-18" in capsys.readouterr().out  # type: ignore[attr-defined]


def test_should_change_the_dataset_fingerprint_with_the_watchlist(tmp_path: Path) -> None:
    first = _watchlist(
        tmp_path, "2026-12-18,CSBR,2026-12-18T14:00:00Z,manual-scanner,,,,a", name="a.csv"
    )
    second = _watchlist(
        tmp_path, "2026-12-18,CSBR,2026-12-18T14:00:00Z,manual-scanner,,,,b", name="b.csv"
    )

    assert _run(tmp_path, first, "one") == 0
    assert _run(tmp_path, second, "two") == 0

    def fingerprint(run: str) -> str:
        manifest = json.loads((tmp_path / "reports" / run / "manifest.json").read_text())
        return str(manifest["dataset_fingerprint"])

    assert fingerprint("one") != fingerprint("two")


def test_should_fail_without_writing_when_the_report_exists(tmp_path: Path) -> None:
    watchlist = _watchlist(tmp_path, "2026-12-18,CSBR,2026-12-18T14:00:00Z,manual-scanner,,,,x")

    assert _run(tmp_path, watchlist) == 0
    assert _run(tmp_path, watchlist) == 1


def test_should_fail_on_an_invalid_watchlist(tmp_path: Path) -> None:
    hindsight = _watchlist(
        tmp_path, "2026-12-18,CSBR,2026-12-21T15:00:00Z,manual-scanner,,,,after the day"
    )

    assert _run(tmp_path, hindsight) == 1
    assert not (tmp_path / "reports").exists()
