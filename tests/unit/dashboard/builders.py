"""Real report folders for dashboard tests, written by the real report writer."""

from decimal import Decimal
from pathlib import Path

from trading_bot_lab.backtest.cli import load_inputs, save_report
from trading_bot_lab.backtest.runner import run_backtest
from trading_bot_lab.strategies.lower_high_short import LowerHighShort

from ..backtest.test_cli import REPOSITORY, _store, _watchlist

INITIAL_EQUITY = Decimal("3000.00")


def write_run(tmp_path: Path, run_id: str, *, kind: str = "backtests") -> Path:
    """A Lower High run on the hand-made pattern day; the short triggers and fills."""
    store = tmp_path / "store"
    if not store.exists():
        _store(tmp_path)
    watchlist = _watchlist(
        tmp_path, "2026-12-18,CSBR,2026-12-18T14:00:00Z,manual-scanner,,,,x", name=f"{run_id}.csv"
    )
    inputs = load_inputs(
        run_id=run_id,
        watchlist_path=watchlist,
        strategy_path=REPOSITORY / "config/strategies/lower-high-short.yaml",
        config_dir=REPOSITORY / "config",
        store=store,
    )
    strategy = LowerHighShort(inputs.strategy_config, inputs.watchlist.is_eligible)
    result = run_backtest(inputs.bars, strategy, inputs.settings, inputs.calendar)
    out = tmp_path / "reports" / kind / run_id
    save_report(
        inputs,
        result,
        strategy_id=strategy.strategy_id,
        strategy_version=strategy.version,
        commit="abc1234",
        out_dir=out,
    )
    return out
