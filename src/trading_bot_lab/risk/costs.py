"""Cost estimate used by risk, built from the approved cost assumptions; `None` means unknown."""

from dataclasses import dataclass
from decimal import Decimal

from trading_bot_lab.config.models import CostAssumptions

BPS = Decimal(10000)


@dataclass(frozen=True, slots=True)
class CostEstimate:
    commission_per_share: Decimal
    min_commission_per_order: Decimal
    adverse_slippage_bps: Decimal
    regulatory_fee_per_share_sold: Decimal
    locate_cost_bps: Decimal | None

    def __post_init__(self) -> None:
        for name in (
            "commission_per_share",
            "min_commission_per_order",
            "adverse_slippage_bps",
            "regulatory_fee_per_share_sold",
        ):
            _require_non_negative(name, getattr(self, name))
        if self.locate_cost_bps is not None:
            _require_non_negative("locate_cost_bps", self.locate_cost_bps)

    def slippage(self, price: Decimal) -> Decimal:
        """Adverse slippage per share at `price`."""
        return price * self.adverse_slippage_bps / BPS

    def locate(self, price: Decimal) -> Decimal:
        """Locate cost per short share at `price`; zero when unknown (risk rejects shorts then)."""
        if self.locate_cost_bps is None:
            return Decimal(0)
        return price * self.locate_cost_bps / BPS

    def commission(self, quantity: int) -> Decimal:
        """Commission of one order: per share, never below the minimum."""
        return max(self.min_commission_per_order, self.commission_per_share * quantity)


def cost_estimate(costs: CostAssumptions) -> CostEstimate | None:
    """The risk estimate, or None when a required cost is unknown (fail closed).

    Each crossing costs half the spread plus the adverse slippage (D2).
    """
    commission = costs.commission_per_share
    minimum = costs.min_commission_per_order
    regulatory = costs.regulatory_fee_per_share_sold
    spread = costs.spread_estimate_bps
    slippage = costs.adverse_slippage_bps
    if commission is None or minimum is None or regulatory is None:
        return None
    if spread is None or slippage is None:
        return None
    return CostEstimate(
        commission_per_share=commission,
        min_commission_per_order=minimum,
        adverse_slippage_bps=spread / 2 + slippage,
        regulatory_fee_per_share_sold=regulatory,
        locate_cost_bps=costs.locate_cost_bps,
    )


def _require_non_negative(name: str, value: object) -> None:
    if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
        raise ValueError(f"{name} must be a finite, non-negative Decimal, got {value!r}")
