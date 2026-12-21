from decimal import Decimal

import pytest
from pydantic import BaseModel, ValidationError

from trading_bot_lab.config.models import Money


class _Amounts(BaseModel):
    amount: Money
    unknown_cost: Money | None


def test_should_parse_money_as_decimal_when_value_is_quoted_string() -> None:
    amounts = _Amounts.model_validate({"amount": "15.00", "unknown_cost": None})

    assert amounts.amount == Decimal("15.00")
    assert isinstance(amounts.amount, Decimal)


def test_should_parse_money_as_decimal_when_value_is_integer() -> None:
    amounts = _Amounts.model_validate({"amount": 3000, "unknown_cost": None})

    assert amounts.amount == Decimal("3000")


def test_should_reject_money_when_value_is_float() -> None:
    with pytest.raises(ValidationError, match="float"):
        _Amounts.model_validate({"amount": 15.1, "unknown_cost": None})


def test_should_keep_none_when_cost_is_unknown() -> None:
    amounts = _Amounts.model_validate({"amount": "1", "unknown_cost": None})

    assert amounts.unknown_cost is None
