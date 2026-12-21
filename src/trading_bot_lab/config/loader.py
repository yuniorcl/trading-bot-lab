from dataclasses import dataclass
from pathlib import Path

import yaml
from pydantic import BaseModel, ValidationError

from trading_bot_lab.config.models import BacktestConfig, RiskConfig, Settings

SETTINGS_FILE = "settings.yaml"
RISK_FILE = "risk.yaml"
BACKTEST_FILE = "backtest.yaml"


class ConfigError(Exception):
    """A configuration file is missing or invalid. Callers must fail closed."""

    def __init__(self, file_name: str, reason: str) -> None:
        super().__init__(f"{file_name}: {reason}")
        self.file_name = file_name
        self.reason = reason


@dataclass(frozen=True, slots=True)
class LabConfig:
    settings: Settings
    risk: RiskConfig
    backtest: BacktestConfig


def load_lab_config(config_dir: Path) -> LabConfig:
    """Load and validate every lab configuration file; no defaults on failure."""
    return LabConfig(
        settings=_load(config_dir, SETTINGS_FILE, Settings),
        risk=_load(config_dir, RISK_FILE, RiskConfig),
        backtest=_load(config_dir, BACKTEST_FILE, BacktestConfig),
    )


def _load[ModelT: BaseModel](config_dir: Path, file_name: str, model: type[ModelT]) -> ModelT:
    path = config_dir / file_name
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise ConfigError(file_name, f"file not found in {config_dir}") from error
    except yaml.YAMLError as error:
        raise ConfigError(file_name, f"invalid YAML: {error}") from error

    if not isinstance(raw, dict):
        raise ConfigError(file_name, "top level must be a mapping")

    try:
        return model.model_validate(raw)
    except ValidationError as error:
        raise ConfigError(file_name, _describe(error)) from error


def _describe(error: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(str(part) for part in detail['loc']) or '<root>'}: {detail['msg']}"
        for detail in error.errors()
    )
