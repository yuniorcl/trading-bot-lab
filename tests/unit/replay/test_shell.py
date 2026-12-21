import io
from pathlib import Path

from trading_bot_lab.backtest.session import BacktestSession
from trading_bot_lab.replay.replay import Replay
from trading_bot_lab.replay.shell import ReplayShell, manual_defaults

from ..backtest.builders import settings
from ..strategies.test_lower_high_short import CONFIG, PATTERN, _bars

BARS = _bars([*PATTERN, ("5.45", "5.50", "5.30", "5.35"), ("5.35", "5.40", "5.25", "5.30")])


def _shell(saved: list[str] | None = None) -> tuple[ReplayShell, io.StringIO]:
    out = io.StringIO()

    def save(run: str) -> Path:
        assert saved is not None
        saved.append(run)
        return Path("reports/replays") / run

    shell = ReplayShell(
        Replay(BARS, BacktestSession(settings(), None)),
        defaults=manual_defaults(CONFIG),
        banner="feed SIP · manual only",
        save=save,
        out=out,
    )
    return shell, out


def _run(shell: ReplayShell, *lines: str) -> None:
    shell.run(io.StringIO("\n".join(lines) + "\n"))


def test_should_start_every_view_with_the_simulation_banner() -> None:
    shell, out = _shell()

    _run(shell, "n", "n 2", "status", "quit")

    views = [block for block in out.getvalue().split("\n\n") if block.strip()]
    assert len(views) >= 3
    assert all(view.lstrip().startswith("SIMULACIÓN") for view in views)
    assert "3/12" in out.getvalue()


def test_should_reject_an_invalid_command_without_advancing() -> None:
    shell, out = _shell()

    _run(shell, "n", "buy now", "status now", "n x", "quit")

    assert out.getvalue().count("usage:") == 3
    assert shell.replay.view().processed == 1


def test_should_enter_a_manual_short_and_flatten_it() -> None:
    shell, out = _shell()

    _run(shell, "n 10", "short 1000 5.81", "n", "flat", "n", "quit")

    text = out.getvalue()
    assert "ALLOW" in text
    orders = shell.replay.session.result().orders
    assert orders[0].intent.origin.kind.value == "MANUAL"
    assert shell.replay.session.result().final_snapshot.open_positions == ()


def test_should_go_until_a_time_in_new_york() -> None:
    shell, _ = _shell()

    _run(shell, "until 09:35", "quit")

    assert shell.replay.view().processed == 5


def test_should_save_the_report_on_request() -> None:
    saved: list[str] = []
    shell, out = _shell(saved)

    _run(shell, "end", "save practice1", "quit")

    assert saved == ["practice1"]
    assert "reports/replays/practice1" in out.getvalue()


def test_should_explain_a_manual_command_that_cannot_apply() -> None:
    shell, out = _shell()

    _run(shell, "n", "flat", "quit")

    assert "no open position" in out.getvalue()


def test_should_save_a_real_report_from_stored_data(tmp_path: Path) -> None:
    from trading_bot_lab.backtest.cli import load_inputs
    from trading_bot_lab.replay.__main__ import build_shell

    from ..backtest.test_cli import REPOSITORY, _store, _watchlist

    watchlist = _watchlist(tmp_path, "2026-12-18,CSBR,2026-12-18T14:00:00Z,manual-scanner,,,,x")
    inputs = load_inputs(
        run_id="replay",
        watchlist_path=watchlist,
        strategy_path=REPOSITORY / "config/strategies/lower-high-short.yaml",
        config_dir=REPOSITORY / "config",
        store=_store(tmp_path),
    )
    shell = build_shell(inputs, bot=False, commit="abc1234", out=tmp_path / "replays")

    shell.execute("end")
    shell.execute("save practice1")

    assert (tmp_path / "replays" / "practice1" / "manifest.json").exists()
    assert '"strategy_id": "manual"' in (tmp_path / "replays/practice1/manifest.json").read_text()
