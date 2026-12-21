"""Recorded-style Alpaca bar pages and a scripted transport: no network in tests."""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from urllib.parse import parse_qs, urlsplit

from trading_bot_lab.market_data.alpaca.client import HttpResponse

FAKE_KEY_ID = "SENTINEL-KEY-ID-1234"
FAKE_SECRET = "SENTINEL-SECRET-5678"  # noqa: S105 - fake sentinel, never a real key
FAKE_ENV = {"ALPACA_DATA_API_KEY_ID": FAKE_KEY_ID, "ALPACA_DATA_API_SECRET_KEY": FAKE_SECRET}


def bar_json(
    t: str,
    o: str = "2.1",
    h: str = "2.25",
    low: str = "2.05",
    c: str = "2.2",
    v: str = "15000",
) -> str:
    """One Alpaca bar as JSON text; numbers are given as their exact JSON spelling."""
    return f'{{"t":"{t}","o":{o},"h":{h},"l":{low},"c":{c},"v":{v},"n":12,"vw":2.17}}'


def page_body(bars: Mapping[str, Sequence[str]], next_page_token: str | None) -> bytes:
    symbols = ",".join(f'"{symbol}":[{",".join(items)}]' for symbol, items in bars.items())
    token = json.dumps(next_page_token)
    return f'{{"bars":{{{symbols}}},"next_page_token":{token}}}'.encode()


def ok(body: bytes) -> HttpResponse:
    return HttpResponse(status=200, headers={}, body=body)


def status(
    code: int,
    body: bytes = b'{"message":"error"}',
    headers: Mapping[str, str] | None = None,
) -> HttpResponse:
    return HttpResponse(status=code, headers=dict(headers or {}), body=body)


@dataclass
class ScriptedTransport:
    """Returns the scripted responses in order and records every request."""

    responses: list[HttpResponse | Exception]
    requests: list[tuple[str, dict[str, str]]] = field(default_factory=list)

    def get(self, url: str, headers: Mapping[str, str]) -> HttpResponse:
        self.requests.append((url, dict(headers)))
        if not self.responses:
            raise AssertionError(f"unexpected request: {url}")
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    def query(self, index: int) -> dict[str, str]:
        params = parse_qs(urlsplit(self.requests[index][0]).query, keep_blank_values=True)
        return {key: values[0] for key, values in params.items()}
