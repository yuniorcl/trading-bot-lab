import shutil
from decimal import Decimal
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from trading_bot_lab.config import ConfigError, LabConfig, load_lab_config
from trading_bot_lab.domain.environment import Environment

REPOSITORY_CONFIG_DIR = Path(__file__).resolve().parents[3] / "config"


@pytest.fixture
def config_dir(tmp_path: Path) -> Path:
    target = tmp_path / "config"
    shutil.copytree(REPOSITORY_CONFIG_DIR, target)
    return target


def _set(config_dir: Path, file_name: str, dotted_key: str, value: object) -> None:
    path = config_dir / file_name
    data = yaml.safe_load(path.read_text())
    assert isinstance(data, dict)
    node: dict[str, object] = data
    *parents, leaf = dotted_key.split(".")
    for key in parents:
        child = node[key]
        assert isinstance(child, dict)
        node = child
    node[leaf] = value
    path.write_text(yaml.safe_dump(data))


def _load_error(config_dir: Path) -> ConfigError:
    with pytest.raises(ConfigError) as error:
        load_lab_config(config_dir)
    return error.value


def test_should_load_valid_settings_when_yaml_matches_schema() -> None:
    config = load_lab_config(REPOSITORY_CONFIG_DIR)

    assert config.settings.environment is Environment.BACKTEST
    assert config.risk.max_concurrent_symbols == 2
    assert config.risk.max_risk_per_trade == Decimal("15.00")
    assert config.backtest.seed == 42


def test_should_keep_none_when_backtest_cost_is_unknown() -> None:
    config = load_lab_config(REPOSITORY_CONFIG_DIR)

    assert config.backtest.costs.commission_per_share is None


def test_should_reject_modification_when_config_is_loaded() -> None:
    config: LabConfig = load_lab_config(REPOSITORY_CONFIG_DIR)

    with pytest.raises(ValidationError):
        config.risk.max_concurrent_symbols = 5  # type: ignore[misc]

    assert config.risk.max_concurrent_symbols == 2


def test_should_reject_config_when_yaml_has_unknown_field(config_dir: Path) -> None:
    _set(config_dir, "risk.yaml", "max_risk_per_trde", "15.00")

    error = _load_error(config_dir)

    assert error.file_name == "risk.yaml"
    assert "max_risk_per_trde" in str(error)


def test_should_reject_config_when_file_is_missing(config_dir: Path) -> None:
    (config_dir / "backtest.yaml").unlink()

    error = _load_error(config_dir)

    assert error.file_name == "backtest.yaml"


def test_should_reject_config_when_yaml_is_malformed(config_dir: Path) -> None:
    (config_dir / "settings.yaml").write_text("environment: [BACKTEST\n")

    error = _load_error(config_dir)

    assert error.file_name == "settings.yaml"


def test_should_reject_config_when_yaml_is_not_a_mapping(config_dir: Path) -> None:
    (config_dir / "risk.yaml").write_text("- just\n- a list\n")

    error = _load_error(config_dir)

    assert error.file_name == "risk.yaml"


@pytest.mark.parametrize(
    ("dotted_key", "value"),
    [("max_concurrent_symbols", 0), ("max_risk_per_trade", "-15.00")],
)
def test_should_reject_config_when_value_is_out_of_range(
    config_dir: Path, dotted_key: str, value: object
) -> None:
    _set(config_dir, "risk.yaml", dotted_key, value)

    error = _load_error(config_dir)

    assert error.file_name == "risk.yaml"
    assert dotted_key in str(error)


def test_should_reject_config_when_money_is_a_float(config_dir: Path) -> None:
    _set(config_dir, "risk.yaml", "max_risk_per_trade", 15.1)

    error = _load_error(config_dir)

    assert "max_risk_per_trade" in str(error)


@pytest.mark.parametrize("file_name", ["settings.yaml", "risk.yaml", "backtest.yaml"])
def test_should_reject_config_when_schema_version_is_unsupported(
    config_dir: Path, file_name: str
) -> None:
    _set(config_dir, file_name, "schema_version", 2)

    error = _load_error(config_dir)

    assert error.file_name == file_name


@pytest.mark.parametrize("value", ["LIVE", "live"])
def test_should_reject_environment_when_value_is_live(config_dir: Path, value: str) -> None:
    _set(config_dir, "settings.yaml", "environment", value)

    error = _load_error(config_dir)

    assert error.file_name == "settings.yaml"
    assert "BACKTEST" in str(error)
    assert "REPLAY" in str(error)
    assert "PAPER" in str(error)


def test_should_reject_allowed_environments_when_they_include_live(config_dir: Path) -> None:
    _set(config_dir, "settings.yaml", "allowed_environments", ["BACKTEST", "LIVE"])

    error = _load_error(config_dir)

    assert error.file_name == "settings.yaml"


def test_should_reject_environment_when_not_in_allowed_list(config_dir: Path) -> None:
    _set(config_dir, "settings.yaml", "environment", "REPLAY")
    _set(config_dir, "settings.yaml", "allowed_environments", ["BACKTEST"])

    error = _load_error(config_dir)

    assert "allowed_environments" in str(error)


def test_should_reject_paper_when_not_explicitly_enabled(config_dir: Path) -> None:
    _set(config_dir, "settings.yaml", "environment", "PAPER")

    error = _load_error(config_dir)

    assert "paper.enabled" in str(error)


def test_should_load_paper_when_explicitly_enabled(config_dir: Path) -> None:
    _set(config_dir, "settings.yaml", "environment", "PAPER")
    _set(config_dir, "settings.yaml", "paper.enabled", True)

    config = load_lab_config(config_dir)

    assert config.settings.environment is Environment.PAPER


@pytest.mark.parametrize("value", ["0", "-0.10", "1.01"])
def test_should_reject_risk_config_when_position_fraction_is_out_of_range(
    config_dir: Path, value: str
) -> None:
    _set(config_dir, "risk.yaml", "max_position_equity_fraction", value)

    assert _load_error(config_dir).file_name == "risk.yaml"


def test_should_load_position_fraction_when_risk_config_is_valid(config_dir: Path) -> None:
    assert load_lab_config(config_dir).risk.max_position_equity_fraction == Decimal("0.25")
