"""Cost estimate used by risk. Built by the phase 3 cost model; `None` means unknown."""

from dataclasses import dataclass
from decimal import Decimal

BPS = Decimal(10000)


@dataclass(frozen=True, slots=True)
class CostEstimate:
    commission_per_share: Decimal
    min_commission_per_order: Decimal
    adverse_slippage_bps: Decimal
    regulatory_fee_per_share_sold: Decimal
    locate_cost_per_share: Decimal | None

    def __post_init__(self) -> None:
        for name in (
            "commission_per_share",
            "min_commission_per_order",
            "adverse_slippage_bps",
            "regulatory_fee_per_share_sold",
        ):
            _require_non_negative(name, getattr(self, name))
        if self.locate_cost_per_share is not None:
            _require_non_negative("locate_cost_per_share", self.locate_cost_per_share)

    def slippage(self, price: Decimal) -> Decimal:
        """Adverse slippage per share at `price`."""
        return price * self.adverse_slippage_bps / BPS

    def commission(self, quantity: int) -> Decimal:
        """Commission of one order: per share, never below the minimum."""
        return max(self.min_commission_per_order, self.commission_per_share * quantity)


def _require_non_negative(name: str, value: object) -> None:
    if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
        raise ValueError(f"{name} must be a finite, non-negative Decimal, got {value!r}")
