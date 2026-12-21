"""Interactive replay: python -m trading_bot_lab.replay (make replay). No network.

Exit status: 0 after quit, 1 when the inputs cannot be loaded.
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from trading_bot_lab.backtest.cli import (
    BacktestInputError,
    RunInputs,
    load_inputs,
    save_report,
)
from trading_bot_lab.backtest.session import BacktestSession
from trading_bot_lab.config import ConfigError
from trading_bot_lab.market_data.store import StoreError
from trading_bot_lab.market_data.watchlist import WatchlistError
from trading_bot_lab.replay.replay import Replay
from trading_bot_lab.replay.shell import ReplayShell, manual_defaults
from trading_bot_lab.risk.limits import RiskLimitsError
from trading_bot_lab.strategies.lower_high_short import LowerHighShort

MANUAL_ID = "manual"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m trading_bot_lab.replay")
    parser.add_argument("--watchlist", type=Path, required=True)
    parser.add_argument("--strategy", type=Path, required=True, help="also gives manual exits")
    parser.add_argument("--bot", choices=("on", "off"), default="on")
    parser.add_argument("--commit", required=True)
    parser.add_argument("--config-dir", type=Path, default=Path("config"))
    parser.add_argument("--store", type=Path, default=Path("data/store"))
    parser.add_argument("--out", type=Path, default=Path("reports/replays"))
    args = parser.parse_args(argv)
    try:
        inputs = load_inputs(
            run_id="replay",
            watchlist_path=args.watchlist,
            strategy_path=args.strategy,
            config_dir=args.config_dir,
            store=args.store,
        )
    except (BacktestInputError, ConfigError, RiskLimitsError, StoreError, WatchlistError) as error:
        print(f"FAILED: {error}", file=sys.stderr)
        return 1
    shell = build_shell(inputs, bot=args.bot == "on", commit=args.commit, out=args.out)
    shell.run(sys.stdin)
    return 0


def build_shell(inputs: RunInputs, *, bot: bool, commit: str, out: Path) -> ReplayShell:
    strategy = LowerHighShort(inputs.strategy_config, inputs.watchlist.is_eligible) if bot else None
    session = BacktestSession(inputs.settings, strategy, inputs.calendar)
    replay = Replay(inputs.bars, session)
    strategy_id = strategy.strategy_id if strategy else MANUAL_ID
    version = strategy.version if strategy else MANUAL_ID

    def save(run: str) -> Path:
        out_dir = out / run
        save_report(
            inputs,
            session.result(),
            strategy_id=strategy_id,
            strategy_version=version,
            commit=commit,
            out_dir=out_dir,
        )
        return out_dir

    mode = f"bot {strategy_id} {version} + manual" if strategy else "manual only"
    days = sorted({entry.trading_day.isoformat() for entry in inputs.watchlist.entries})
    banner = f"feed SIP · {', '.join(days)} · {mode}"
    if inputs.missing:
        banner += f" · missing: {', '.join(inputs.missing)}"
    return ReplayShell(
        replay,
        defaults=manual_defaults(inputs.strategy_config),
        banner=banner,
        save=save,
        out=sys.stdout,
    )


if __name__ == "__main__":
    sys.exit(main())
