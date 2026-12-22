from datetime import time
from decimal import Decimal
from pathlib import Path

import pytest
import yaml

from trading_bot_lab.config import ConfigError
from trading_bot_lab.strategies.config import load_lower_high_short_config

REPOSITORY_FILE = Path(__file__).resolve().parents[3] / "config/strategies/lower-high-short.yaml"


def _write(tmp_path: Path, **changes: object) -> Path:
    raw = yaml.safe_load(REPOSITORY_FILE.read_text())
    for dotted, value in changes.items():
        *parents, leaf = dotted.split("__")
        node = raw
        for part in parents:
            node = node[part]
        node[leaf] = value
    path = tmp_path / "strategy.yaml"
    path.write_text(yaml.safe_dump(raw))
    return path


def test_should_load_the_approved_lower_high_rules() -> None:
    config = load_lower_high_short_config(REPOSITORY_FILE)

    assert config.version == "0.1.0"
    assert config.status == "DRAFT"
    assert config.rule_parameters.swing_confirmation_bars == 2
    assert config.rule_parameters.stop_offset == Decimal("0.01")
    assert (config.entry_window.start_et, config.entry_window.end_et) == (time(9, 35), time(15, 30))
    assert config.exits.time_exit_et == time(15, 45)
    assert [(t.r_multiple, t.fraction) for t in config.exits.targets] == [
        (Decimal(1), Decimal("0.5")),
        (Decimal(2), Decimal("0.5")),
    ]
    assert config.exits.max_entries_per_symbol_per_day == 1


def test_should_refuse_a_null_rule_parameter(tmp_path: Path) -> None:
    path = _write(tmp_path, rule_parameters__swing_confirmation_bars=None)

    with pytest.raises(ConfigError, match="swing_confirmation_bars"):
        load_lower_high_short_config(path)


def test_should_refuse_an_unknown_field(tmp_path: Path) -> None:
    path = _write(tmp_path, filters__min_gap_pct="20")

    with pytest.raises(ConfigError, match="min_gap_pct"):
        load_lower_high_short_config(path)


def test_should_refuse_a_time_exit_before_the_entry_window_ends(tmp_path: Path) -> None:
    path = _write(tmp_path, exits__time_exit_et="15:00")

    with pytest.raises(ConfigError, match="time_exit_et"):
        load_lower_high_short_config(path)


def test_should_keep_premarket_off_in_the_approved_lower_high_rules() -> None:
    assert load_lower_high_short_config(REPOSITORY_FILE).premarket is False


def test_should_default_premarket_to_off_when_the_field_is_absent(tmp_path: Path) -> None:
    raw = yaml.safe_load(REPOSITORY_FILE.read_text())
    raw.pop("premarket", None)
    path = tmp_path / "strategy.yaml"
    path.write_text(yaml.safe_dump(raw))

    assert load_lower_high_short_config(path).premarket is False


def test_should_refuse_a_premarket_entry_window_when_premarket_is_off(tmp_path: Path) -> None:
    path = _write(tmp_path, entry_window__start_et="08:00")

    with pytest.raises(ConfigError, match="entry_window"):
        load_lower_high_short_config(path)


def test_should_accept_a_04_00_entry_window_when_premarket_is_on(tmp_path: Path) -> None:
    path = _write(tmp_path, premarket=True, entry_window__start_et="04:00")

    config = load_lower_high_short_config(path)

    assert (config.premarket, config.entry_window.start_et) == (True, time(4, 0))


def test_should_refuse_an_entry_window_before_04_00_when_premarket_is_on(tmp_path: Path) -> None:
    path = _write(tmp_path, premarket=True, entry_window__start_et="03:30")

    with pytest.raises(ConfigError, match="entry_window"):
        load_lower_high_short_config(path)
