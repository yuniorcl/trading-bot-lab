"""Risk limits copied from the validated risk config, refusing modes the MVP lacks (D2)."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Self

from trading_bot_lab.config.models import RiskConfig

_MUST_BE_FALSE = ("allow_average_down", "allow_add_to_position", "allow_reversal")
_MUST_BE_TRUE = (
    "require_stop_plan",
    "reserve_pending_entry_risk",
    "block_on_unknown_cost",
    "block_on_unknown_short_availability",
    "block_on_unknown_order_state",
    "daily_limit_latched",
    "allow_protective_reductions_when_blocked",
)


class RiskLimitsError(ValueError):
    """The risk config asks for a mode the MVP does not implement."""


@dataclass(frozen=True, slots=True)
class RiskLimits:
    max_risk_per_trade: Decimal
    daily_loss_limit: Decimal
    max_concurrent_symbols: int
    max_symbol_price: Decimal
    max_gross_exposure_equity_multiple: Decimal
    max_position_equity_fraction: Decimal

    @classmethod
    def from_config(cls, config: RiskConfig) -> Self:
        unsupported = [name for name in _MUST_BE_FALSE if getattr(config, name)]
        unsupported += [name for name in _MUST_BE_TRUE if not getattr(config, name)]
        if unsupported:
            raise RiskLimitsError(
                f"risk config switches not supported in the MVP: {', '.join(unsupported)}"
            )
        return cls(
            max_risk_per_trade=config.max_risk_per_trade,
            daily_loss_limit=config.daily_loss_limit,
            max_concurrent_symbols=config.max_concurrent_symbols,
            max_symbol_price=config.max_symbol_price,
            max_gross_exposure_equity_multiple=config.max_gross_exposure_equity_multiple,
            max_position_equity_fraction=config.max_position_equity_fraction,
        )
