"""The exit plan armed for a position: absolute stop, targets in R, time exit, breakeven."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from itertools import pairwise

from trading_bot_lab.domain.trading import (
    Direction,
    InvalidTradingObjectError,
    require_enum,
    require_identifier,
    require_order_price,
    require_positive_quantity,
    require_symbol,
    require_utc,
)

MAX_TARGETS = 5


class InvalidExitPlanError(ValueError):
    """The plan cannot be armed as given."""


class BreakevenMode(StrEnum):
    NONE = "NONE"
    ENTRY_PRICE = "ENTRY_PRICE"


def _require_finite_decimal(name: str, value: object) -> Decimal:
    if not isinstance(value, Decimal) or not value.is_finite():
        raise InvalidExitPlanError(f"{name} must be a finite Decimal, got {value!r}")
    return value


@dataclass(frozen=True, slots=True)
class Target:
    r_multiple: Decimal
    fraction: Decimal

    def __post_init__(self) -> None:
        if _require_finite_decimal("r_multiple", self.r_multiple) <= 0:
            raise InvalidExitPlanError(f"r_multiple must be positive, got {self.r_multiple}")
        fraction = _require_finite_decimal("fraction", self.fraction)
        if not 0 < fraction <= 1:
            raise InvalidExitPlanError(f"fraction must be in (0, 1], got {fraction}")


@dataclass(frozen=True, slots=True)
class ExitPlan:
    plan_id: str
    version: str
    symbol: str
    direction: Direction
    stop: Decimal
    targets: tuple[Target, ...]
    max_quantity: int
    exit_by: datetime
    breakeven: BreakevenMode

    def __post_init__(self) -> None:
        try:
            require_identifier("plan_id", self.plan_id)
            require_identifier("version", self.version)
            require_symbol(self.symbol)
            require_enum("direction", self.direction, Direction)
            require_order_price("stop", self.stop)
            require_positive_quantity("max_quantity", self.max_quantity)
            require_utc("exit_by", self.exit_by)
            require_enum("breakeven", self.breakeven, BreakevenMode)
        except InvalidTradingObjectError as error:
            raise InvalidExitPlanError(str(error)) from error
        self._validate_targets()

    def _validate_targets(self) -> None:
        targets = self.targets
        if not isinstance(targets, tuple) or not all(isinstance(t, Target) for t in targets):
            raise InvalidExitPlanError("targets must be a tuple of Target")
        if not 1 <= len(targets) <= MAX_TARGETS:
            raise InvalidExitPlanError(
                f"a plan needs 1 to {MAX_TARGETS} targets, got {len(targets)}"
            )
        multiples = [target.r_multiple for target in targets]
        if any(later <= earlier for earlier, later in pairwise(multiples)):
            raise InvalidExitPlanError(f"target R multiples must strictly increase: {multiples}")
        if sum((target.fraction for target in targets), Decimal(0)) > 1:
            raise InvalidExitPlanError("target fractions add up to more than 100 %")

    @property
    def fully_targeted(self) -> bool:
        return sum((target.fraction for target in self.targets), Decimal(0)) == 1
