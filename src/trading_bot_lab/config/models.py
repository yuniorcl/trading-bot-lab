"""Typed, immutable models of the lab configuration files.

Pydantic lives only at this boundary; the domain uses plain dataclasses. Every model
forbids unknown fields so a typo fails loudly instead of being ignored.
"""

from datetime import time
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from trading_bot_lab.domain.environment import Environment


def _reject_float(value: object) -> object:
    if isinstance(value, float):
        raise ValueError(
            "money values must be quoted strings or integers, not floats "
            "(a float may already have lost precision)"
        )
    return value


Money = Annotated[Decimal, BeforeValidator(_reject_float)]
"""Exact monetary or ratio value. Accepts str, int or Decimal; rejects float."""

PositiveMoney = Annotated[Money, Field(gt=0)]
NonNegativeMoney = Annotated[Money, Field(ge=0)]
SchemaVersion = Literal[1]


class _ConfigModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# --- settings.yaml -----------------------------------------------------------------


class PaperSettings(_ConfigModel):
    enabled: bool
    provider: Literal["alpaca"]
    require_explicit_arm: bool
    expected_account_env: str
    require_reconciliation: bool


class ExecutionSettings(_ConfigModel):
    worker_count: Literal[1]
    default_mode: Literal["MANUAL", "HYBRID", "SYSTEMATIC"]
    allow_external_position_adoption: bool
    allow_network_by_default: bool
    emergency_stop_initially_armed: bool
    stale_after_seconds: int = Field(gt=0)


class SessionWindow(_ConfigModel):
    enabled: bool
    start_et: time
    end_et: time

    @model_validator(mode="after")
    def _start_before_end(self) -> Self:
        if self.start_et >= self.end_et:
            raise ValueError("start_et must be earlier than end_et")
        return self


class SessionSettings(_ConfigModel):
    timezone: Literal["America/New_York"]
    premarket: SessionWindow
    regular: SessionWindow
    after_hours_enabled: bool
    overnight_intent_allowed: bool
    no_new_entries_minutes_before_close: int = Field(ge=0)
    target_flat_minutes_before_close: int = Field(ge=0)


class DataSettings(_ConfigModel):
    default_provider: Literal["csv", "alpaca"]
    timeframes: list[Literal["1m", "5m"]] = Field(min_length=1)
    data_dir: Path
    timestamp_storage: Literal["UTC"]
    allow_incomplete_bars: bool


class PersistenceSettings(_ConfigModel):
    sqlite_dir: Path
    parquet_dir: Path
    report_dir: Path


class Settings(_ConfigModel):
    schema_version: SchemaVersion
    environment: Environment
    allowed_environments: list[Environment] = Field(min_length=1)
    paper: PaperSettings
    execution: ExecutionSettings
    session: SessionSettings
    data: DataSettings
    persistence: PersistenceSettings

    @model_validator(mode="after")
    def _environment_is_explicitly_allowed(self) -> Self:
        if self.environment not in self.allowed_environments:
            raise ValueError(
                f"environment {self.environment} is not in allowed_environments "
                f"{[env.value for env in self.allowed_environments]}"
            )
        if self.environment is Environment.PAPER and not self.paper.enabled:
            raise ValueError("environment PAPER requires paper.enabled: true")
        return self


# --- risk.yaml ---------------------------------------------------------------------


class RiskConfig(_ConfigModel):
    schema_version: SchemaVersion
    currency: Literal["USD"]
    initial_equity: PositiveMoney
    max_risk_per_trade: PositiveMoney
    daily_loss_limit: PositiveMoney
    max_concurrent_symbols: int = Field(ge=1)
    max_symbol_price: PositiveMoney
    max_gross_exposure_equity_multiple: PositiveMoney
    max_position_equity_fraction: Annotated[Money, Field(gt=0, le=1)]
    allow_average_down: bool
    allow_add_to_position: bool
    allow_reversal: bool
    require_stop_plan: bool
    reserve_pending_entry_risk: bool
    block_on_unknown_cost: bool
    block_on_unknown_short_availability: bool
    block_on_unknown_order_state: bool
    daily_limit_latched: bool
    allow_protective_reductions_when_blocked: bool


# --- backtest.yaml -----------------------------------------------------------------


class CostAssumptions(_ConfigModel):
    """None means unknown: it is never replaced by zero."""

    # hypothesis: not validated; broker_schedule: taken from a real broker's fees (ADR-011).
    basis: Literal["hypothesis", "broker_schedule"]
    commission_per_share: NonNegativeMoney | None
    min_commission_per_order: NonNegativeMoney | None
    regulatory_fee_per_share_sold: NonNegativeMoney | None
    spread_estimate_bps: NonNegativeMoney | None
    adverse_slippage_bps: NonNegativeMoney | None
    locate_cost_bps: NonNegativeMoney | None
    max_volume_participation_pct: Annotated[Money, Field(gt=0, le=100)] | None


class PremarketAssumptions(_ConfigModel):
    """Execution hypotheses for 04:00-09:30 ET (ADR-014); None means unknown."""

    spread_estimate_bps: NonNegativeMoney | None
    adverse_slippage_bps: NonNegativeMoney | None
    max_volume_participation_pct: Annotated[Money, Field(gt=0, le=100)] | None
    marketable_limit_offset_bps: NonNegativeMoney | None


class ShortAssumptions(_ConfigModel):
    availability_source: str | None
    assume_unlimited_locates: bool


class ValidationTargets(_ConfigModel):
    split_chronological_pct: tuple[int, int, int]
    min_historical_closed_trades_target: int = Field(ge=1)
    min_oos_profit_factor_target: PositiveMoney
    min_paper_sessions_target: int = Field(ge=1)
    positive_net_expectancy_required: bool
    max_drawdown_budget: PositiveMoney | None

    @model_validator(mode="after")
    def _split_adds_up_to_100(self) -> Self:
        if any(part <= 0 for part in self.split_chronological_pct):
            raise ValueError("split_chronological_pct parts must be positive")
        if sum(self.split_chronological_pct) != 100:
            raise ValueError("split_chronological_pct must add up to 100")
        return self


class BacktestConfig(_ConfigModel):
    schema_version: SchemaVersion
    seed: int
    signal_execution: Literal["next_observable_event"]
    ambiguous_intrabar_policy: Literal["conservative_stop_first"]
    require_closed_bars: bool
    allow_missing_costs_for_certification: bool
    exploratory_scenarios_enabled: bool
    costs: CostAssumptions
    premarket: PremarketAssumptions
    short: ShortAssumptions
    validation: ValidationTargets

    @model_validator(mode="after")
    def _assumed_locates_are_exploratory(self) -> Self:
        if self.short.assume_unlimited_locates and not self.exploratory_scenarios_enabled:
            raise ValueError(
                "short.assume_unlimited_locates requires exploratory_scenarios_enabled: "
                "assumed locates cannot certify executability"
            )
        return self
