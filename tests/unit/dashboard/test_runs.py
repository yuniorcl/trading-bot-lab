from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from trading_bot_lab.dashboard.runs import RunStatus, list_runs, load_run

from .builders import write_run


def test_should_list_valid_and_incomplete_runs(tmp_path: Path) -> None:
    write_run(tmp_path, "good")
    broken = tmp_path / "reports" / "backtests" / "broken"
    broken.mkdir(parents=True)
    (broken / "trades.csv").write_text("status\n")

    runs = list_runs(tmp_path / "reports")

    by_id = {run.run_id: run for run in runs}
    good, bad = by_id["good"], by_id["broken"]
    assert good.status is RunStatus.OK
    assert (good.kind, good.strategy_id, good.strategy_version) == (
        "backtests",
        "lower_high_short",
        "0.1.0",
    )
    assert good.certified is False
    assert any("locates" in reason for reason in good.not_certified_reasons)
    assert good.entries_proposed == 1
    assert bad.status is RunStatus.INCOMPLETE
    assert bad.reason == "manifest.json missing"
    assert bad.net is None


def test_should_mark_an_unparsable_run_as_incomplete(tmp_path: Path) -> None:
    run = write_run(tmp_path, "garbled")
    (run / "metrics.json").write_text("{not json")

    (listed,) = list_runs(tmp_path / "reports")

    assert listed.status is RunStatus.INCOMPLETE
    assert "metrics.json" in listed.reason


def test_should_list_replays_too(tmp_path: Path) -> None:
    write_run(tmp_path, "practice", kind="replays")

    (listed,) = list_runs(tmp_path / "reports")

    assert (listed.kind, listed.run_id) == ("replays", "practice")


def test_should_list_saved_lab_runs(tmp_path: Path) -> None:
    write_run(tmp_path, "tuned", kind="lab")

    (listed,) = list_runs(tmp_path / "reports")

    assert (listed.kind, listed.run_id) == ("lab", "tuned")


def test_should_list_nothing_when_there_are_no_reports(tmp_path: Path) -> None:
    assert list_runs(tmp_path / "missing") == ()


def test_should_load_every_file_of_a_run(tmp_path: Path) -> None:
    detail = load_run(write_run(tmp_path, "good"))

    assert detail.summary.status is RunStatus.OK
    assert detail.orders is not None
    entry = detail.orders[0]
    assert (entry.purpose, entry.side, entry.order_type, entry.origin) == (
        "OPEN",
        "SELL",
        "MARKET",
        "STRATEGY",
    )
    assert entry.submitted_at == datetime(2026, 12, 18, 14, 40, tzinfo=UTC)
    assert entry.stop_loss == Decimal("5.81")
    fill = detail.fills[0]
    assert (fill.client_order_id, fill.side) == (entry.client_order_id, "SELL")
    assert isinstance(fill.price, Decimal)
    assert detail.equity[0].equity == Decimal("3000.00")
    assert detail.symbol_days == (("CSBR", datetime(2026, 12, 18).date()),)


def test_should_open_an_old_report_without_orders(tmp_path: Path) -> None:
    run = write_run(tmp_path, "old")
    (run / "orders.csv").unlink()

    detail = load_run(run)

    assert detail.summary.status is RunStatus.OK
    assert detail.orders is None
    assert detail.fills


def test_should_list_only_the_manifest_fields_that_differ(tmp_path: Path) -> None:
    from trading_bot_lab.dashboard.runs import manifest_differences

    write_run(tmp_path, "one")
    (run,) = list_runs(tmp_path / "reports")
    changed = {**run.manifest, "config_hash": "different"}

    assert manifest_differences([run.manifest, changed]) == ["config_hash"]
    assert manifest_differences([run.manifest, run.manifest]) == []
