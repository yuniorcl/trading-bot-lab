"""Strategy port for the backtest (and later the engine): closed bars in, entry proposals out.

The runner, not the strategy, owns ids and times (change backtest-runner, D7).
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol

from trading_bot_lab.domain.market_bar import MarketBar
from trading_bot_lab.domain.trading import (
    InvalidTradingObjectError,
    OrderType,
    Side,
    require_enum,
    require_positive_price,
    require_positive_quantity,
    require_utc,
)
from trading_bot_lab.hybrid.plan import BreakevenMode, Target


class InvalidProposalError(ValueError):
    """A strategy produced a proposal the runner cannot turn into an intent."""


@dataclass(frozen=True, slots=True)
class EntryProposal:
    side: Side
    order_type: OrderType
    quantity: int
    limit_price: Decimal | None
    stop_price: Decimal | None
    stop_loss: Decimal
    targets: tuple[Target, ...]
    breakeven: BreakevenMode
    exit_by: datetime
    evidence: tuple[tuple[str, str], ...]

    def __post_init__(self) -> None:
        try:
            require_enum("side", self.side, Side)
            require_enum("order_type", self.order_type, OrderType)
            require_positive_quantity("quantity", self.quantity)
            require_positive_price("stop_loss", self.stop_loss)
            require_utc("exit_by", self.exit_by)
            require_enum("breakeven", self.breakeven, BreakevenMode)
        except InvalidTradingObjectError as error:
            raise InvalidProposalError(str(error)) from error
        if not isinstance(self.targets, tuple) or not all(
            isinstance(t, Target) for t in self.targets
        ):
            raise InvalidProposalError("targets must be a tuple of Target")
        if not isinstance(self.evidence, tuple):
            raise InvalidProposalError("evidence must be a tuple of (key, value) pairs")


class Strategy(Protocol):
    @property
    def strategy_id(self) -> str: ...

    @property
    def version(self) -> str: ...

    def on_bar(self, bar: MarketBar, history: Sequence[MarketBar]) -> Sequence[EntryProposal]:
        """Decide on a closed bar; `history` holds only this symbol's bars known so far."""
        ...
