from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from trading_bot_lab.backtest.strategy import EntryProposal
from trading_bot_lab.domain.market_bar import MarketBar
from trading_bot_lab.domain.trading import OrderType, Side
from trading_bot_lab.hybrid.plan import BreakevenMode, Target
from trading_bot_lab.strategies.config import load_lower_high_short_config
from trading_bot_lab.strategies.lower_high_short import LowerHighShort, confirmed_swing_highs

from ..backtest.builders import SESSION_OPEN, bar

CONFIG = load_lower_high_short_config(
    Path(__file__).resolve().parents[3] / "config/strategies/lower-high-short.yaml"
)

# H1 = 6.00 (bar 2), support 5.50 (bar 4), H2 = 5.80 (bar 6) confirmed by bar 8, trigger bar 9.
PATTERN = (
    ("5.70", "5.75", "5.65", "5.70"),
    ("5.70", "5.85", "5.68", "5.80"),
    ("5.80", "6.00", "5.78", "5.90"),
    ("5.90", "5.95", "5.60", "5.65"),
    ("5.65", "5.70", "5.50", "5.60"),
    ("5.60", "5.75", "5.58", "5.70"),
    ("5.70", "5.80", "5.65", "5.72"),
    ("5.72", "5.78", "5.60", "5.62"),
    ("5.62", "5.70", "5.52", "5.55"),
    ("5.55", "5.58", "5.40", "5.45"),
)


def _bars(
    rows: Sequence[tuple[str, str, str, str]],
    *,
    first_minute: int = 0,
    volumes: Sequence[int] | None = None,
) -> list[MarketBar]:
    return [
        bar(first_minute + i, *row, volume=volumes[i] if volumes else 10000)
        for i, row in enumerate(rows)
    ]


def _always(symbol: str, instant: datetime) -> bool:
    return True


def _replay(
    bars: Sequence[MarketBar], eligible: Callable[[str, datetime], bool] = _always
) -> list[tuple[int, EntryProposal]]:
    strategy = LowerHighShort(CONFIG, eligible)
    proposals: list[tuple[int, EntryProposal]] = []
    for i, current in enumerate(bars):
        proposals += [(i, p) for p in strategy.on_bar(current, bars[: i + 1])]
    return proposals


# --- Swings -----------------------------------------------------------------------------------


def test_should_confirm_a_swing_high_only_after_two_later_bars() -> None:
    bars = _bars(PATTERN[:5])

    assert confirmed_swing_highs(bars[:4], 2) == []
    assert confirmed_swing_highs(bars, 2) == [2]


def test_should_not_count_a_tie_as_a_swing_high() -> None:
    rows = [*PATTERN[:5]]
    rows[3] = ("5.90", "6.00", "5.60", "5.65")

    assert confirmed_swing_highs(_bars(rows), 2) == []


# --- Entry ------------------------------------------------------------------------------------


def test_should_propose_a_short_when_a_bar_closes_below_the_support_of_a_lower_high() -> None:
    proposals = _replay(_bars(PATTERN))

    ((index, proposal),) = proposals
    assert index == 9
    assert (proposal.side, proposal.order_type, proposal.quantity) == (
        Side.SELL,
        OrderType.MARKET,
        10000,
    )
    assert proposal.stop_loss == Decimal("5.81")
    assert proposal.targets == (
        Target(Decimal(1), Decimal("0.5")),
        Target(Decimal(2), Decimal("0.5")),
    )
    assert proposal.breakeven is BreakevenMode.ENTRY_PRICE
    assert proposal.exit_by == datetime(2026, 12, 18, 20, 45, tzinfo=UTC)  # 15:45 ET
    evidence = dict(proposal.evidence)
    assert (evidence["h1"], evidence["h2"], evidence["support"]) == ("6.00", "5.80", "5.50")


def test_should_round_the_stop_up_to_a_valid_price_when_the_lower_high_is_sub_penny() -> None:
    rows = [*PATTERN[:6], ("5.70", "5.7992", "5.65", "5.72"), *PATTERN[7:]]

    ((_, proposal),) = _replay(_bars(rows))

    assert proposal.stop_loss == Decimal("5.81")  # 5.7992 + 0.01 = 5.8092, up to the cent
    assert dict(proposal.evidence)["h2"] == "5.7992"


def test_should_void_the_setup_when_price_reaches_the_stop_first() -> None:
    rows = [*PATTERN[:9], ("5.55", "5.81", "5.52", "5.60"), PATTERN[9]]

    assert _replay(_bars(rows)) == []


def test_should_not_use_future_bars() -> None:
    bars = _bars([*PATTERN, ("5.45", "5.50", "5.30", "5.35")])

    assert _replay(bars[:-1]) == [(i, p) for i, p in _replay(bars) if i < len(bars) - 1]


def test_should_only_take_the_first_close_below_the_support() -> None:
    rows = [*PATTERN, ("5.45", "5.50", "5.30", "5.35")]
    selected_at = SESSION_OPEN + timedelta(minutes=10, seconds=30)  # after the first break

    def eligible(symbol: str, instant: datetime) -> bool:
        return instant >= selected_at

    assert _replay(_bars(rows), eligible) == []


def test_should_not_trigger_on_the_bar_that_confirms_the_swing() -> None:
    rows = [*PATTERN]
    rows[8] = ("5.62", "5.70", "5.45", "5.48")  # confirms H2 and closes below the support

    assert [i for i, _ in _replay(_bars(rows))] == [9]


# --- Filters ----------------------------------------------------------------------------------


def test_should_not_propose_above_the_session_vwap() -> None:
    rows = [("5.00", "5.05", "4.95", "5.00"), *PATTERN]
    volumes = [5_000_000, *([10000] * len(PATTERN))]

    assert _replay(_bars(rows, volumes=volumes)) == []


def test_should_not_propose_before_the_symbol_was_selected() -> None:
    selected_at = SESSION_OPEN + timedelta(minutes=90)  # 11:00 ET

    def eligible(symbol: str, instant: datetime) -> bool:
        return instant >= selected_at

    assert _replay(_bars(PATTERN), eligible) == []


def test_should_not_propose_before_the_entry_window_opens() -> None:
    early = _bars(PATTERN, first_minute=-6)  # trigger bar available at 09:34 ET
    on_time = _bars(PATTERN, first_minute=-5)  # trigger bar available at 09:35 ET

    assert _replay(early) == []
    assert [i for i, _ in _replay(on_time)] == [9]


def test_should_not_propose_outside_the_price_range() -> None:
    def scaled(row: tuple[str, str, str, str]) -> tuple[str, str, str, str]:
        o, h, low, c = (Decimal(v) * 2 for v in row)
        return (str(o), str(h), str(low), str(c))

    assert _replay(_bars([scaled(row) for row in PATTERN])) == []


def test_should_propose_at_most_once_per_symbol_and_day() -> None:
    def lower(row: tuple[str, str, str, str]) -> tuple[str, str, str, str]:
        return tuple(str(Decimal(v) - Decimal("0.60")) for v in row)  # type: ignore[return-value]

    rows = [*PATTERN, *(lower(row) for row in PATTERN)]

    assert [i for i, _ in _replay(_bars(rows))] == [9]


def test_should_only_use_todays_bars() -> None:
    # Yesterday's swing high (7.00) would pair with today's first one (6.00) as a lower high.
    highs = ("6.50", "6.80", "7.00", "6.80", "6.50")
    yesterday = [
        bar(i, "6.45", high, "6.40", "6.45", start=SESSION_OPEN - timedelta(days=1))
        for i, high in enumerate(highs)
    ]
    bars = [*yesterday, *_bars(PATTERN)]

    assert [i for i, _ in _replay(bars)] == [len(yesterday) + 9]
