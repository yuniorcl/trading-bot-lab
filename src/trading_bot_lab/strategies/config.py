"""Validated config of the Lower High SHORT strategy (change first-strategy-hypothesis, D5)."""

from datetime import time
from pathlib import Path
from typing import Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from trading_bot_lab.config import ConfigError
from trading_bot_lab.config.models import PositiveMoney
from trading_bot_lab.market_data.calendar import PREMARKET_START_ET, REGULAR_OPEN_ET


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Universe(_Model):
    source: Literal["watchlist"]
    min_gap_pct: PositiveMoney
    max_float_shares: int = Field(gt=0)
    require_point_in_time_float: bool


class Filters(_Model):
    min_price: PositiveMoney
    max_price: PositiveMoney
    below_vwap: bool


class RuleParameters(_Model):
    swing_confirmation_bars: int = Field(ge=1)
    stop_offset: PositiveMoney
    requested_quantity: int = Field(ge=1)


class EntryWindow(_Model):
    start_et: time
    end_et: time


class TargetConfig(_Model):
    r_multiple: PositiveMoney
    fraction: PositiveMoney


class Exits(_Model):
    targets: tuple[TargetConfig, ...]
    breakeven: Literal["NONE", "ENTRY_PRICE"]
    time_exit_et: time
    max_entries_per_symbol_per_day: Literal[1]


class LowerHighShortConfig(_Model):
    id: Literal["lower_high_short"]
    version: str = Field(min_length=1)
    status: Literal["DRAFT", "BACKTESTED", "OUT_OF_SAMPLE_REVIEWED", "REJECTED", "NEEDS_DATA"]
    enabled: bool
    mode: Literal["SYSTEMATIC"]
    side: Literal["SHORT"]
    timeframe: Literal["1m"]
    premarket: bool = False  # ADR-014: opt in to 04:00-09:30 ET bars and execution
    universe: Universe
    filters: Filters
    rule_parameters: RuleParameters
    entry_window: EntryWindow
    exits: Exits

    @model_validator(mode="after")
    def _coherent(self) -> Self:
        if self.filters.min_price >= self.filters.max_price:
            raise ValueError("filters.min_price must be below filters.max_price")
        earliest = PREMARKET_START_ET if self.premarket else REGULAR_OPEN_ET
        if self.entry_window.start_et < earliest:
            raise ValueError(
                f"entry_window.start_et must be at or after {earliest:%H:%M} ET "
                f"with premarket {'on' if self.premarket else 'off'}"
            )
        if self.entry_window.start_et >= self.entry_window.end_et:
            raise ValueError("entry_window.start_et must be earlier than end_et")
        if self.exits.time_exit_et <= self.entry_window.end_et:
            raise ValueError("exits.time_exit_et must be after entry_window.end_et")
        return self


def load_lower_high_short_config(path: Path) -> LowerHighShortConfig:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise ConfigError(path.name, "file not found") from error
    except yaml.YAMLError as error:
        raise ConfigError(path.name, f"invalid YAML: {error}") from error
    if not isinstance(raw, dict):
        raise ConfigError(path.name, "top level must be a mapping")
    try:
        return LowerHighShortConfig.model_validate(raw)
    except ValidationError as error:
        details = "; ".join(
            f"{'.'.join(str(p) for p in d['loc']) or '<root>'}: {d['msg']}" for d in error.errors()
        )
        raise ConfigError(path.name, details) from error
