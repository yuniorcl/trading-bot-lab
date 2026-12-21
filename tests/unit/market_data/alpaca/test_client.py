import http.client
import io
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime
from email.message import Message

import pytest

from tests.fixtures.alpaca import FAKE_ENV, FAKE_KEY_ID, FAKE_SECRET
from trading_bot_lab.domain.market_bar import Timeframe
from trading_bot_lab.market_data.alpaca.client import (
    BARS_URL,
    BarRequest,
    CredentialsError,
    InvalidRequestError,
    TransportError,
    UrllibTransport,
    credentials_from_env,
)

START = datetime(2026, 3, 6, 13, 0, tzinfo=UTC)
END = datetime(2026, 3, 6, 21, 0, tzinfo=UTC)


def test_should_build_credentials_when_both_variables_are_set() -> None:
    credentials = credentials_from_env(FAKE_ENV)

    assert credentials.headers() == {
        "APCA-API-KEY-ID": FAKE_KEY_ID,
        "APCA-API-SECRET-KEY": FAKE_SECRET,
    }


@pytest.mark.parametrize("missing", ["ALPACA_DATA_API_KEY_ID", "ALPACA_DATA_API_SECRET_KEY"])
def test_should_name_missing_variable_without_values_when_credentials_are_incomplete(
    missing: str,
) -> None:
    environ = {**FAKE_ENV, missing: ""}

    with pytest.raises(CredentialsError, match=missing) as raised:
        credentials_from_env(environ)

    assert FAKE_KEY_ID not in str(raised.value)
    assert FAKE_SECRET not in str(raised.value)


def test_should_hide_values_when_credentials_are_printed() -> None:
    text = repr(credentials_from_env(FAKE_ENV))

    assert FAKE_KEY_ID not in text
    assert FAKE_SECRET not in text


def test_should_send_every_parameter_explicitly_when_building_first_request() -> None:
    request = BarRequest(
        symbols=("ABCD", "WXYZ"), timeframe=Timeframe.ONE_MINUTE, start=START, end=END
    )

    assert request.url(page_token=None) == (
        f"{BARS_URL}?symbols=ABCD%2CWXYZ&timeframe=1Min"
        "&start=2026-03-06T13%3A00%3A00Z&end=2026-03-06T21%3A00%3A00Z"
        "&feed=sip&adjustment=raw&asof=-&sort=asc&limit=10000"
    )


def test_should_add_page_token_when_continuing() -> None:
    request = BarRequest(symbols=("ABCD",), timeframe=Timeframe.FIVE_MINUTES, start=START, end=END)

    url = request.url(page_token="QUJD==")  # noqa: S106 - pagination token, not a secret

    assert "timeframe=5Min" in url
    assert url.endswith("&page_token=QUJD%3D%3D")


@pytest.mark.parametrize(
    ("symbols", "start", "end", "fragment"),
    [
        (("abcd",), START, END, "symbol"),
        ((), START, END, "symbol"),
        (("ABCD",), END, START, "start"),
        (("ABCD",), START.replace(tzinfo=None), END, "UTC"),
        (("ABCD",), START.replace(microsecond=500), END, "whole second"),
    ],
)
def test_should_refuse_request_when_parameters_are_invalid(
    symbols: tuple[str, ...], start: datetime, end: datetime, fragment: str
) -> None:
    with pytest.raises(InvalidRequestError, match=fragment):
        BarRequest(symbols=symbols, timeframe=Timeframe.ONE_MINUTE, start=start, end=end)


# --- UrllibTransport (urlopen replaced: no network) ---------------------------------------


def _raise(error: BaseException) -> Callable[..., object]:
    def fake_urlopen(*_args: object, **_kwargs: object) -> object:
        raise error

    return fake_urlopen


@pytest.mark.parametrize(
    "error",
    [
        http.client.RemoteDisconnected("closed"),
        http.client.IncompleteRead(b"partial"),
        ConnectionResetError("reset"),
        urllib.error.URLError("dns"),
        TimeoutError("slow"),
    ],
    ids=["remote-disconnected", "incomplete-read", "connection-reset", "url-error", "timeout"],
)
def test_should_raise_transport_error_when_connection_fails(
    monkeypatch: pytest.MonkeyPatch, error: BaseException
) -> None:
    monkeypatch.setattr(urllib.request, "urlopen", _raise(error))

    with pytest.raises(TransportError):
        UrllibTransport().get("https://data.alpaca.markets/v2/stocks/bars", {})


def test_should_return_status_and_body_when_server_answers_with_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    error = urllib.error.HTTPError(
        "https://x", 403, "Forbidden", Message(), io.BytesIO(b'{"message":"plan"}')
    )
    monkeypatch.setattr(urllib.request, "urlopen", _raise(error))

    response = UrllibTransport().get("https://data.alpaca.markets/v2/stocks/bars", {})

    assert (response.status, response.body) == (403, b'{"message":"plan"}')
