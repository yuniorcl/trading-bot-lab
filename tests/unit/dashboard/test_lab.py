import csv
from dataclasses import replace
from datetime import date, time
from decimal import Decimal
from pathlib import Path

import pytest

from trading_bot_lab.backtest.report import REPORT_FILES
from trading_bot_lab.dashboard.lab import (
    LAB_UNIVERSE_REASON,
    LabParameterError,
    LabParameters,
    apply,
    available_days,
    parameter_differences,
    run_lab,
    save_lab_run,
)
from trading_bot_lab.strategies.config import load_lower_high_short_config

from ..backtest.test_cli import REPOSITORY, _store
from ..strategies.test_lower_high_short import PATTERN
from .builders import write_run

CONFIG_DIR = REPOSITORY / "config"
STRATEGY = REPOSITORY / "config/strategies/lower-high-short.yaml"
DAY = date(2026, 12, 18)


def _defaults() -> LabParameters:
    return LabParameters.from_config(load_lower_high_short_config(STRATEGY))


def _lab(tmp_path: Path, parameters: LabParameters | None = None):  # type: ignore[no-untyped-def]
    store = tmp_path / "store" if (tmp_path / "store").exists() else _store(tmp_path)
    return run_lab(
        store=store,
        config_dir=CONFIG_DIR,
        strategy_path=STRATEGY,
        symbol="CSBR",
        day=DAY,
        parameters=parameters or _defaults(),
        commit="abc1234",
    )


def test_should_list_stored_days_with_their_regular_bars(tmp_path: Path) -> None:
    (coverage,) = available_days(_store(tmp_path))

    regular = len(PATTERN) + 1
    assert (coverage.symbol, coverage.day, coverage.regular_bars) == ("CSBR", DAY, regular)
    assert coverage.expected_bars == 390
    assert coverage.incomplete
    assert coverage.label == f"CSBR 2026-12-18 · {regular}/390"


def test_should_start_from_the_yaml_values() -> None:
    parameters = _defaults()

    assert parameters.stop_offset == Decimal("0.01")
    assert parameters.swing_confirmation_bars == 2
    assert (parameters.entry_start, parameters.entry_end) == (time(9, 35), time(15, 30))
    assert parameters.target_r == (Decimal("1"), Decimal("2"))


def test_should_apply_valid_overrides() -> None:
    config = load_lower_high_short_config(STRATEGY)

    changed = apply(config, replace(_defaults(), stop_offset=Decimal("0.05"), below_vwap=False))

    assert changed.rule_parameters.stop_offset == Decimal("0.05")
    assert changed.filters.below_vwap is False
    assert changed.exits.targets[0].fraction == config.exits.targets[0].fraction


def test_should_reject_an_entry_window_that_ends_before_it_starts() -> None:
    config = load_lower_high_short_config(STRATEGY)

    with pytest.raises(LabParameterError, match="entry_window"):
        apply(config, replace(_defaults(), entry_start=time(15, 0), entry_end=time(10, 0)))


def test_should_give_the_same_fills_as_the_backtest_cli(tmp_path: Path) -> None:
    cli_run = write_run(tmp_path, "cli")
    with (cli_run / "fills.csv").open() as handle:
        cli = [
            (r["side"], r["quantity"], r["price"], r["filled_at"]) for r in csv.DictReader(handle)
        ]

    lab = _lab(tmp_path)

    assert cli
    assert [
        (f.side, str(f.quantity), str(f.price), f.filled_at.isoformat()) for f in lab.fills
    ] == cli


def test_should_mark_the_lab_universe_and_record_the_parameters(tmp_path: Path) -> None:
    lab = _lab(tmp_path, replace(_defaults(), stop_offset=Decimal("0.03")))

    assert LAB_UNIVERSE_REASON in lab.manifest.not_certified_reasons
    assert lab.manifest.strategy_config["rule_parameters"]["stop_offset"] == "0.03"
    assert lab.run_id.startswith("lab-CSBR-2026-12-18-")
    assert lab.orders and lab.orders[0].purpose == "OPEN"
    assert lab.equity


def test_should_name_only_the_parameters_that_changed() -> None:
    base = _defaults()

    assert parameter_differences(base, replace(base, stop_offset=Decimal("0.05"))) == [
        "stop_offset"
    ]
    assert parameter_differences(base, base) == []


def test_should_save_once_and_never_overwrite(tmp_path: Path) -> None:
    lab = _lab(tmp_path)
    reports = tmp_path / "reports"

    saved = save_lab_run(lab, reports)

    assert saved == reports / "lab" / lab.run_id
    assert sorted(p.name for p in saved.iterdir()) == sorted(REPORT_FILES)
    before = (saved / "manifest.json").read_bytes()
    with pytest.raises(FileExistsError):
        save_lab_run(lab, reports)
    assert (saved / "manifest.json").read_bytes() == before


def test_should_start_with_premarket_off_from_the_yaml() -> None:
    assert _defaults().premarket is False


def test_should_accept_a_premarket_window_only_with_premarket_on() -> None:
    config = load_lower_high_short_config(STRATEGY)
    early = replace(_defaults(), entry_start=time(7, 0))

    with pytest.raises(LabParameterError, match="entry_window"):
        apply(config, early)
    changed = apply(config, replace(early, premarket=True))

    assert (changed.premarket, changed.entry_window.start_et) == (True, time(7, 0))


def test_should_mark_a_premarket_lab_run_as_a_premarket_hypothesis(tmp_path: Path) -> None:
    lab = _lab(tmp_path, replace(_defaults(), premarket=True))

    assert lab.manifest.not_certified_reasons[-1] == "premarket execution is a hypothesis"
    assert lab.settings.premarket is not None
