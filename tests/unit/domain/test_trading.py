from datetime import UTC, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from trading_bot_lab.domain.trading import (
    Decision,
    Direction,
    InvalidTradingObjectError,
    OrderIntent,
    OrderType,
    Origin,
    OriginKind,
    Purpose,
    RiskDecision,
    Side,
    Signal,
)

DECISION_AT = datetime(2026, 12, 18, 14, 45, tzinfo=UTC)
STRATEGY_ORIGIN = Origin.strategy("first-pullback", "0.1.0", signal_id="sig-0001")


def _signal(**overrides: object) -> Signal:
    fields: dict[str, object] = {
        "signal_id": "sig-0001",
        "strategy_id": "first-pullback",
        "strategy_version": "0.1.0",
        "symbol": "CSBR",
        "direction": Direction.LONG,
        "decision_at": DECISION_AT,
        "data_as_of": DECISION_AT - timedelta(seconds=1),
        "evidence": (("pullback_low", "5.89"), ("trigger", "5.95")),
    }
    fields.update(overrides)
    return Signal(**fields)  # type: ignore[arg-type]


def _intent(**overrides: object) -> OrderIntent:
    fields: dict[str, object] = {
        "client_order_id": "run1-0001",
        "symbol": "CSBR",
        "side": Side.BUY,
        "purpose": Purpose.OPEN,
        "quantity": 100,
        "order_type": OrderType.LIMIT,
        "limit_price": Decimal("5.25"),
        "stop_price": None,
        "stop_loss": Decimal("5.00"),
        "origin": STRATEGY_ORIGIN,
    }
    fields.update(overrides)
    return OrderIntent(**fields)  # type: ignore[arg-type]


def _decision(**overrides: object) -> RiskDecision:
    fields: dict[str, object] = {
        "client_order_id": "run1-0001",
        "decided_at": DECISION_AT,
        "decision": Decision.ALLOW,
        "requested_quantity": 100,
        "authorised_quantity": 60,
        "reasons": (),
    }
    fields.update(overrides)
    return RiskDecision(**fields)  # type: ignore[arg-type]


# --- Signal -------------------------------------------------------------------------------


@pytest.mark.parametrize("data_as_of", [DECISION_AT, DECISION_AT - timedelta(minutes=1)])
def test_should_create_signal_when_data_is_not_after_decision(data_as_of: datetime) -> None:
    signal = _signal(data_as_of=data_as_of)

    assert signal.evidence == (("pullback_low", "5.89"), ("trigger", "5.95"))


def test_should_reject_signal_when_data_is_after_decision() -> None:
    with pytest.raises(InvalidTradingObjectError, match="lookahead"):
        _signal(data_as_of=DECISION_AT + timedelta(seconds=1))


@pytest.mark.parametrize(
    "field",
    ["decision_at", "data_as_of"],
)
@pytest.mark.parametrize(
    "value",
    [
        datetime(2026, 12, 18, 14, 45),
        datetime(2026, 12, 18, 9, 45, tzinfo=ZoneInfo("America/New_York")),
    ],
    ids=["naive", "new-york"],
)
def test_should_reject_signal_when_time_is_not_utc(field: str, value: datetime) -> None:
    with pytest.raises(InvalidTradingObjectError, match="UTC"):
        _signal(**{field: value, "data_as_of": value} if field == "decision_at" else {field: value})


@pytest.mark.parametrize(
    "overrides",
    [{"strategy_id": ""}, {"strategy_version": ""}, {"symbol": "csbr"}, {"direction": "LONG"}],
    ids=["no-strategy", "no-version", "bad-symbol", "text-direction"],
)
def test_should_reject_signal_when_identity_is_invalid(overrides: dict[str, object]) -> None:
    with pytest.raises(InvalidTradingObjectError):
        _signal(**overrides)


# --- Order intent -------------------------------------------------------------------------


def test_should_create_limit_entry_when_fields_are_valid() -> None:
    intent = _intent()

    assert intent.entry_price == Decimal("5.25")
    assert intent.direction is Direction.LONG


@pytest.mark.parametrize(
    ("side", "purpose", "direction"),
    [
        (Side.BUY, Purpose.OPEN, Direction.LONG),
        (Side.SELL, Purpose.OPEN, Direction.SHORT),
        (Side.SELL, Purpose.CLOSE, Direction.LONG),
        (Side.BUY, Purpose.CLOSE, Direction.SHORT),
    ],
)
def test_should_derive_position_direction_from_side_and_purpose(
    side: Side, purpose: Purpose, direction: Direction
) -> None:
    stop_loss = None
    if purpose is Purpose.OPEN:
        stop_loss = Decimal("5.00") if side is Side.BUY else Decimal("5.50")
    intent = _intent(side=side, purpose=purpose, stop_loss=stop_loss)

    assert intent.direction is direction


@pytest.mark.parametrize(
    ("order_type", "limit_price", "stop_price"),
    [
        (OrderType.MARKET, None, None),
        (OrderType.LIMIT, Decimal("5.25"), None),
        (OrderType.STOP, None, Decimal("5.25")),
        (OrderType.STOP_LIMIT, Decimal("5.30"), Decimal("5.25")),
    ],
)
def test_should_accept_prices_when_they_match_the_order_type(
    order_type: OrderType, limit_price: Decimal | None, stop_price: Decimal | None
) -> None:
    intent = _intent(order_type=order_type, limit_price=limit_price, stop_price=stop_price)

    assert intent.order_type is order_type


@pytest.mark.parametrize(
    ("order_type", "limit_price", "stop_price"),
    [
        (OrderType.MARKET, Decimal("5.25"), None),
        (OrderType.MARKET, None, Decimal("5.25")),
        (OrderType.LIMIT, None, None),
        (OrderType.LIMIT, Decimal("5.25"), Decimal("5.20")),
        (OrderType.STOP, None, None),
        (OrderType.STOP_LIMIT, Decimal("5.30"), None),
    ],
)
def test_should_reject_intent_when_prices_do_not_match_the_order_type(
    order_type: OrderType, limit_price: Decimal | None, stop_price: Decimal | None
) -> None:
    with pytest.raises(InvalidTradingObjectError, match="price"):
        _intent(order_type=order_type, limit_price=limit_price, stop_price=stop_price)


@pytest.mark.parametrize("price", ["5.255", "1.001", "12.3456"])
def test_should_reject_sub_penny_price_when_at_or_above_one_dollar(price: str) -> None:
    with pytest.raises(InvalidTradingObjectError, match="increment"):
        _intent(limit_price=Decimal(price), stop_loss=Decimal("1.00"))


@pytest.mark.parametrize("price", ["0.5525", "0.0001", "0.99"])
def test_should_accept_four_decimals_when_price_is_below_one_dollar(price: str) -> None:
    intent = _intent(
        limit_price=Decimal(price), stop_loss=None, purpose=Purpose.CLOSE, side=Side.SELL
    )

    assert intent.limit_price == Decimal(price)


@pytest.mark.parametrize("price", ["0.00005", "0", "-1.00", "NaN", "Infinity"])
def test_should_reject_price_when_not_a_positive_valid_increment(price: str) -> None:
    with pytest.raises(InvalidTradingObjectError):
        _intent(limit_price=Decimal(price), stop_loss=None, purpose=Purpose.CLOSE, side=Side.SELL)


def test_should_reject_price_when_it_is_a_float() -> None:
    with pytest.raises(InvalidTradingObjectError, match="Decimal"):
        _intent(limit_price=5.25)


@pytest.mark.parametrize("quantity", [0, -5, True, 10.0, Decimal("10")])
def test_should_reject_intent_when_quantity_is_not_a_positive_int(quantity: object) -> None:
    with pytest.raises(InvalidTradingObjectError, match="quantity"):
        _intent(quantity=quantity)


@pytest.mark.parametrize("client_order_id", ["", "run 1", "x" * 65, "run/1"])
def test_should_reject_intent_when_client_order_id_is_invalid(client_order_id: str) -> None:
    with pytest.raises(InvalidTradingObjectError, match="client_order_id"):
        _intent(client_order_id=client_order_id)


@pytest.mark.parametrize(
    "overrides",
    [{"symbol": "csbr"}, {"side": "BUY"}, {"purpose": "OPEN"}, {"order_type": "LIMIT"}],
    ids=["bad-symbol", "text-side", "text-purpose", "text-type"],
)
def test_should_reject_intent_when_enums_or_symbol_are_invalid(
    overrides: dict[str, object],
) -> None:
    with pytest.raises(InvalidTradingObjectError):
        _intent(**overrides)


def test_should_only_support_day_time_in_force() -> None:
    assert _intent().time_in_force.value == "DAY"


# --- Entry stop ---------------------------------------------------------------------------


def test_should_reject_entry_when_stop_loss_is_missing() -> None:
    with pytest.raises(InvalidTradingObjectError, match="stop_loss"):
        _intent(stop_loss=None)


@pytest.mark.parametrize("stop_loss", ["5.25", "5.30"])
def test_should_reject_long_entry_when_stop_is_not_below_entry(stop_loss: str) -> None:
    with pytest.raises(InvalidTradingObjectError, match="below"):
        _intent(stop_loss=Decimal(stop_loss))


@pytest.mark.parametrize("stop_loss", ["5.25", "5.20"])
def test_should_reject_short_entry_when_stop_is_not_above_entry(stop_loss: str) -> None:
    with pytest.raises(InvalidTradingObjectError, match="above"):
        _intent(side=Side.SELL, stop_loss=Decimal(stop_loss))


def test_should_compare_stop_with_stop_price_when_entry_is_a_stop_order() -> None:
    with pytest.raises(InvalidTradingObjectError, match="below"):
        _intent(
            order_type=OrderType.STOP,
            limit_price=None,
            stop_price=Decimal("5.25"),
            stop_loss=Decimal("5.40"),
        )


def test_should_accept_market_entry_when_stop_cannot_be_compared() -> None:
    intent = _intent(order_type=OrderType.MARKET, limit_price=None, stop_loss=Decimal("5.00"))

    assert intent.entry_price is None


def test_should_reject_entry_when_stop_loss_breaks_the_increment_rule() -> None:
    with pytest.raises(InvalidTradingObjectError, match="increment"):
        _intent(stop_loss=Decimal("5.005"))


def test_should_reject_close_intent_when_it_has_a_stop_loss() -> None:
    with pytest.raises(InvalidTradingObjectError, match="stop_loss"):
        _intent(side=Side.SELL, purpose=Purpose.CLOSE, stop_loss=Decimal("5.00"))


# --- Risk decision ------------------------------------------------------------------------


def test_should_create_partial_allow_when_quantity_is_within_request() -> None:
    decision = _decision()

    assert decision.authorised_quantity == 60
    assert decision.is_allowed


@pytest.mark.parametrize("authorised", [0, 101, -1])
def test_should_reject_allow_when_authorised_quantity_is_out_of_range(authorised: int) -> None:
    with pytest.raises(InvalidTradingObjectError, match="authorised_quantity"):
        _decision(authorised_quantity=authorised)


def test_should_create_reject_when_it_has_reasons_and_zero_quantity() -> None:
    decision = _decision(
        decision=Decision.REJECT, authorised_quantity=0, reasons=("daily loss limit latched",)
    )

    assert not decision.is_allowed


@pytest.mark.parametrize("reasons", [(), ("",)])
def test_should_reject_reject_decision_when_it_has_no_reason(reasons: tuple[str, ...]) -> None:
    with pytest.raises(InvalidTradingObjectError, match="reason"):
        _decision(decision=Decision.REJECT, authorised_quantity=0, reasons=reasons)


def test_should_reject_reject_decision_when_quantity_is_not_zero() -> None:
    with pytest.raises(InvalidTradingObjectError, match="authorised_quantity"):
        _decision(decision=Decision.REJECT, authorised_quantity=10, reasons=("over budget",))


def test_should_reject_decision_when_decided_at_is_not_utc() -> None:
    with pytest.raises(InvalidTradingObjectError, match="UTC"):
        _decision(decided_at=datetime(2026, 12, 18, 14, 45))


# --- Origin and signal reference --------------------------------------------------------------


@pytest.mark.parametrize("signal_id", ["", "sig 1", "x" * 65])
def test_should_reject_signal_when_signal_id_is_invalid(signal_id: str) -> None:
    with pytest.raises(InvalidTradingObjectError, match="signal_id"):
        _signal(signal_id=signal_id)


def test_should_keep_strategy_and_signal_when_origin_is_a_strategy() -> None:
    intent = _intent()

    assert intent.origin.kind is OriginKind.STRATEGY
    assert (intent.origin.strategy_id, intent.origin.strategy_version) == (
        "first-pullback",
        "0.1.0",
    )
    assert intent.origin.signal_id == "sig-0001"


def test_should_create_origin_from_the_signal_it_comes_from() -> None:
    signal = _signal()

    origin = Origin.from_signal(signal)

    assert origin == Origin.strategy("first-pullback", "0.1.0", signal_id="sig-0001")


def test_should_accept_manual_origin_without_strategy_or_signal() -> None:
    intent = _intent(origin=Origin.manual())

    assert intent.origin.kind is OriginKind.MANUAL
    assert intent.origin.strategy_id is None
    assert intent.origin.signal_id is None


def test_should_accept_strategy_exit_without_signal() -> None:
    origin = Origin.strategy("hybrid-risk-manager", "0.1.0")

    intent = _intent(side=Side.SELL, purpose=Purpose.CLOSE, stop_loss=None, origin=origin)

    assert intent.origin.signal_id is None


def test_should_reject_strategy_entry_when_it_has_no_signal() -> None:
    with pytest.raises(InvalidTradingObjectError, match="signal_id"):
        _intent(origin=Origin.strategy("first-pullback", "0.1.0"))


@pytest.mark.parametrize(
    "fields",
    [
        {
            "kind": OriginKind.STRATEGY,
            "strategy_id": "",
            "strategy_version": "0.1.0",
            "signal_id": None,
        },
        {
            "kind": OriginKind.STRATEGY,
            "strategy_id": "s",
            "strategy_version": None,
            "signal_id": None,
        },
        {
            "kind": OriginKind.MANUAL,
            "strategy_id": "s",
            "strategy_version": None,
            "signal_id": None,
        },
        {
            "kind": OriginKind.MANUAL,
            "strategy_id": None,
            "strategy_version": None,
            "signal_id": "sig-1",
        },
        {
            "kind": OriginKind.STRATEGY,
            "strategy_id": "s",
            "strategy_version": "1",
            "signal_id": "bad id",
        },
        {"kind": "MANUAL", "strategy_id": None, "strategy_version": None, "signal_id": None},
    ],
    ids=[
        "no-strategy-id",
        "no-version",
        "manual-with-strategy",
        "manual-with-signal",
        "bad-signal-id",
        "text-kind",
    ],
)
def test_should_reject_origin_when_fields_do_not_match_its_kind(fields: dict[str, object]) -> None:
    with pytest.raises(InvalidTradingObjectError):
        Origin(**fields)  # type: ignore[arg-type]


def test_should_reject_intent_when_origin_is_missing() -> None:
    with pytest.raises(InvalidTradingObjectError, match="origin"):
        _intent(origin=None)


@pytest.mark.parametrize(
    "evidence",
    [[("k", "v")], (["k", "v"],), (("k",),), (("k", 1),), (("", "v"),)],
    ids=["list", "inner-list", "single", "non-text", "empty-key"],
)
def test_should_reject_signal_when_evidence_is_not_text_pairs(evidence: object) -> None:
    with pytest.raises(InvalidTradingObjectError, match="evidence"):
        _signal(evidence=evidence)


@pytest.mark.parametrize(
    ("price", "expected"),
    [
        ("8.2692", "8.27"),  # sub-penny print above $1: up to the next cent
        ("5.81", "5.81"),  # already valid: unchanged
        ("0.53456", "0.5346"),  # below $1: up to the next 0.0001
        ("0.99995", "1.0000"),  # crossing $1 lands on a valid price
    ],
)
def test_should_round_a_price_up_to_the_minimum_increment(price: str, expected: str) -> None:
    from trading_bot_lab.domain.trading import require_order_price, round_up_to_increment

    rounded = round_up_to_increment(Decimal(price))

    assert rounded == Decimal(expected)
    require_order_price("stop_loss", rounded)


@pytest.mark.parametrize(
    ("price", "expected"),
    [("3.9801", "3.98"), ("5.81", "5.81"), ("0.50973", "0.5097"), ("1.0049", "1.00")],
)
def test_should_round_a_price_down_to_the_minimum_increment(price: str, expected: str) -> None:
    from trading_bot_lab.domain.trading import require_order_price, round_down_to_increment

    rounded = round_down_to_increment(Decimal(price))

    assert rounded == Decimal(expected)
    require_order_price("limit_price", rounded)
