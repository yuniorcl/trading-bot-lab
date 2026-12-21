from trading_bot_lab.domain.environment import Environment


def test_should_expose_only_simulated_members_when_listing_environment() -> None:
    assert {member.value for member in Environment} == {"BACKTEST", "REPLAY", "PAPER"}
