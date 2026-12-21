"""Blocks outbound network access for the whole test suite.

The `test` container already runs with no network; this guard makes an attempt fail
immediately and explicitly, also when tests run in a container that has network.
"""

import socket
from typing import NoReturn

import pytest


class NetworkAccessBlockedError(RuntimeError):
    """Raised when a test tries to reach the network.

    Deliberately not an OSError, so callers that retry or swallow socket errors
    cannot hide the attempt.
    """


def _block(*_args: object, **_kwargs: object) -> NoReturn:
    raise NetworkAccessBlockedError("Network access is not allowed in tests")


def block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket, "getaddrinfo", _block)
    monkeypatch.setattr(socket.socket, "connect", _block)
    monkeypatch.setattr(socket.socket, "connect_ex", _block)
