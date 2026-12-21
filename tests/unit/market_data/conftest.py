import pytest

from trading_bot_lab.market_data.calendar import UsEquityCalendar


@pytest.fixture(scope="session")
def calendar() -> UsEquityCalendar:
    """One XNYS calendar for the whole session: creating it takes about a second."""
    return UsEquityCalendar()
