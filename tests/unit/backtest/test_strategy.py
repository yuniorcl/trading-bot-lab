from datetime import datetime
from decimal import Decimal

import pytest

from trading_bot_lab.backtest.strategy import EntryProposal, InvalidProposalError
from trading_bot_lab.domain.trading import OrderType, Side
from trading_bot_lab.hybrid.plan import BreakevenMode

from .builders import HALF_AND_HALF, SESSION_OPEN, proposal


def test_should_accept_a_valid_proposal() -> None:
    accepted = proposal()

    assert accepted.side is Side.BUY
    assert accepted.targets == HALF_AND_HALF


@pytest.mark.parametrize(
    "overrides",
    [
        {"side": "BUY"},
        {"order_type": "MARKET"},
        {"quantity": 0},
        {"quantity": True},
        {"stop_loss": 5.0},
        {"exit_by": datetime(2026, 12, 18, 20, 0)},
        {"evidence": [("rule", "x")]},
        {"breakeven": "NONE"},
        {"targets": list(HALF_AND_HALF)},
    ],
    ids=lambda overrides: next(iter(overrides)),
)
def test_should_refuse_an_invalid_proposal(overrides: dict[str, object]) -> None:
    fields: dict[str, object] = {
        "side": Side.BUY,
        "order_type": OrderType.MARKET,
        "quantity": 100,
        "limit_price": None,
        "stop_price": None,
        "stop_loss": Decimal("5.00"),
        "targets": HALF_AND_HALF,
        "breakeven": BreakevenMode.NONE,
        "exit_by": SESSION_OPEN,
        "evidence": (("rule", "x"),),
    } | overrides

    with pytest.raises(InvalidProposalError):
        EntryProposal(**fields)  # type: ignore[arg-type]
