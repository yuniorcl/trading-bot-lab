from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest

from trading_bot_lab.backtest.manifest import RunManifest, build_manifest
from trading_bot_lab.backtest.metrics import compute_metrics, entry_stats
from trading_bot_lab.backtest.report import REPORT_FILES, write_report
from trading_bot_lab.backtest.runner import BacktestResult, run_backtest
from trading_bot_lab.backtest.trades import TradeBook, trades_of
from trading_bot_lab.config import LabConfig, load_lab_config
from trading_bot_lab.domain.trading import OrderType

from .builders import WIDE_LIMITS, ScriptedStrategy, bar, on_minute, proposal, settings

CONFIG_DIR = Path(__file__).resolve().parents[3] / "config"


def _config() -> LabConfig:
    return load_lab_config(CONFIG_DIR)


def _manifest(config: LabConfig) -> RunManifest:
    return build_manifest(
        run_id="run1",
        strategy_id="scripted",
        strategy_version="0.1.0",
        risk=config.risk,
        backtest=config.backtest,
        dataset_fingerprint="abc123",
        code_commit="a16d985",
    )


def test_should_mark_an_exploratory_run_as_not_certified() -> None:
    manifest = _manifest(_config())

    assert not manifest.certified
    assert any("locates" in reason for reason in manifest.not_certified_reasons)
    assert any("hypothesis" in reason for reason in manifest.not_certified_reasons)
    assert (manifest.seed, manifest.dataset_fingerprint, manifest.code_commit) == (
        42,
        "abc123",
        "a16d985",
    )


def test_should_change_the_config_hash_when_a_cost_changes() -> None:
    config = _config()
    costs = config.backtest.costs.model_copy(update={"adverse_slippage_bps": Decimal("11")})
    changed = replace(config, backtest=config.backtest.model_copy(update={"costs": costs}))

    assert _manifest(config).config_hash == _manifest(config).config_hash
    assert _manifest(changed).config_hash != _manifest(config).config_hash


def _run() -> tuple[BacktestResult, TradeBook]:
    bars = [
        bar(0, "5.05", "5.06", "5.01", "5.02"),
        bar(1, "5.05", "5.06", "4.98", "5.02"),
        bar(2, "5.05", "5.22", "5.03", "5.21"),
        bar(3, "5.21", "5.25", "5.19", "5.22"),
    ]
    entry = proposal(order_type=OrderType.LIMIT, limit_price="5.00", stop_loss="4.80", quantity=100)
    result = run_backtest(bars, ScriptedStrategy(on_minute(0, entry)), settings(WIDE_LIMITS))
    return result, trades_of(result, bars)


def _write(out_dir: Path) -> None:
    result, book = _run()
    metrics = compute_metrics(
        book.closed,
        equity=result.equity,
        initial_equity=Decimal("3000.00"),
        entries=entry_stats(result),
    )
    write_report(
        out_dir,
        manifest=_manifest(_config()),
        metrics=metrics,
        book=book,
        result=result,
        initial_equity=Decimal("3000.00"),
    )


def test_should_write_byte_identical_reports_for_the_same_run(tmp_path: Path) -> None:
    _write(tmp_path / "a")
    _write(tmp_path / "b")

    for name in REPORT_FILES:
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()
    summary = (tmp_path / "a" / "summary.md").read_text()
    assert "not certified" in summary
    assert "approximate" in summary
    trades = (tmp_path / "a" / "trades.csv").read_text().splitlines()
    assert trades[0].startswith("status,symbol,direction")
    assert len(trades) == 2  # header and the trade still open (50 of 100 shares held)
    assert trades[1].startswith("open,CSBR,LONG")
    fills = (tmp_path / "a" / "fills.csv").read_text().splitlines()
    assert len(fills) == 3  # header, entry, TARGET_1


def test_should_refuse_to_overwrite_and_write_nothing(tmp_path: Path) -> None:
    (tmp_path / "metrics.json").write_text("keep")

    with pytest.raises(FileExistsError):
        _write(tmp_path)

    assert sorted(p.name for p in tmp_path.iterdir()) == ["metrics.json"]
    assert (tmp_path / "metrics.json").read_text() == "keep"


def test_should_count_entries_proposed_rejected_and_filled() -> None:
    result, book = _run()

    entries = entry_stats(result)

    assert (entries.proposed, entries.rejected, entries.filled) == (1, 0, 1)
    assert entries.fill_ratio == Decimal(1)
    assert (len(book.closed), len(book.open)) == (0, 1)
