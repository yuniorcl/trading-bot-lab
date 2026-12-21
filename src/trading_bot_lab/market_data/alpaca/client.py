"""Credentials, request building and the HTTP transport port for Alpaca historical bars."""

import http.client
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Protocol
from urllib.parse import urlencode

from trading_bot_lab.domain.market_bar import SYMBOL_PATTERN, Timeframe

BARS_ENDPOINT = "/v2/stocks/bars"
BARS_URL = f"https://data.alpaca.markets{BARS_ENDPOINT}"
KEY_ID_VARIABLE = "ALPACA_DATA_API_KEY_ID"
SECRET_KEY_VARIABLE = "ALPACA_DATA_API_SECRET_KEY"  # noqa: S105 - variable name, not a secret
PAGE_LIMIT = 10_000
ALPACA_TIMEFRAMES = {Timeframe.ONE_MINUTE: "1Min", Timeframe.FIVE_MINUTES: "5Min"}
REQUEST_TIMEOUT_SECONDS = 30


class AlpacaError(RuntimeError):
    """Base error of the Alpaca adapter. Messages never contain credentials."""


class CredentialsError(AlpacaError):
    pass


class InvalidRequestError(AlpacaError):
    pass


class TransportError(AlpacaError):
    """The request did not get an HTTP answer (DNS, connection, timeout)."""


@dataclass(frozen=True, slots=True)
class AlpacaCredentials:
    key_id: str = field(repr=False)
    secret_key: str = field(repr=False)

    def headers(self) -> dict[str, str]:
        return {"APCA-API-KEY-ID": self.key_id, "APCA-API-SECRET-KEY": self.secret_key}

    def redact(self, text: str) -> str:
        """Defence in depth: remove credential values from any text that may be shown."""
        for secret in (self.key_id, self.secret_key):
            text = text.replace(secret, "***")
        return text


def credentials_from_env(environ: Mapping[str, str]) -> AlpacaCredentials:
    missing = [name for name in (KEY_ID_VARIABLE, SECRET_KEY_VARIABLE) if not environ.get(name)]
    if missing:
        raise CredentialsError(
            f"missing environment variable(s) {', '.join(missing)}: fill them in .env "
            "(see .env.example) and run through the `fetch` service"
        )
    return AlpacaCredentials(
        key_id=environ[KEY_ID_VARIABLE], secret_key=environ[SECRET_KEY_VARIABLE]
    )


@dataclass(frozen=True, slots=True)
class HttpResponse:
    status: int
    headers: Mapping[str, str]  # keys in lower case
    body: bytes


class HttpTransport(Protocol):
    def get(self, url: str, headers: Mapping[str, str]) -> HttpResponse: ...


class UrllibTransport:
    """Production transport (stdlib). Not unit-tested: tests never reach the network."""

    def get(self, url: str, headers: Mapping[str, str]) -> HttpResponse:
        request = urllib.request.Request(url, headers=dict(headers), method="GET")  # noqa: S310
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:  # noqa: S310
                return HttpResponse(
                    status=response.status,
                    headers={key.lower(): value for key, value in response.headers.items()},
                    body=response.read(),
                )
        except urllib.error.HTTPError as error:
            return HttpResponse(
                status=error.code,
                headers={key.lower(): value for key, value in error.headers.items()},
                body=error.read(),
            )
        except (OSError, http.client.HTTPException) as error:
            # URLError, timeouts and resets are OSError; a connection dropped while reading
            # raises http.client errors. All of them are retried as transport failures.
            raise TransportError(f"request failed: {type(error).__name__}: {error}") from error


@dataclass(frozen=True, slots=True)
class BarRequest:
    symbols: tuple[str, ...]
    timeframe: Timeframe
    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        if not self.symbols:
            raise InvalidRequestError("at least one symbol is required")
        for symbol in self.symbols:
            if not SYMBOL_PATTERN.fullmatch(symbol):
                raise InvalidRequestError(f"invalid symbol {symbol!r}")
        if self.timeframe not in ALPACA_TIMEFRAMES:
            raise InvalidRequestError(f"unsupported timeframe {self.timeframe!r}")
        for name, instant in (("start", self.start), ("end", self.end)):
            if instant.tzinfo is None or instant.utcoffset() != timedelta(0):
                raise InvalidRequestError(f"{name} must be a UTC datetime")
            if instant.microsecond:
                raise InvalidRequestError(f"{name} must be a whole second")
        if self.start >= self.end:
            raise InvalidRequestError("start must be before end")

    def params(self) -> dict[str, str]:
        """Every parameter with a server default is explicit, so the manifest is complete."""
        return {
            "symbols": ",".join(self.symbols),
            "timeframe": ALPACA_TIMEFRAMES[self.timeframe],
            "start": _rfc3339(self.start),
            "end": _rfc3339(self.end),
            "feed": "sip",
            "adjustment": "raw",
            "asof": "-",
            "sort": "asc",
            "limit": str(PAGE_LIMIT),
        }

    def url(self, page_token: str | None) -> str:
        params = self.params()
        if page_token is not None:
            params["page_token"] = page_token
        return f"{BARS_URL}?{urlencode(params)}"


def _rfc3339(instant: datetime) -> str:
    return instant.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
