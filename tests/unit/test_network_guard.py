import socket

import pytest

from tests.network_guard import NetworkAccessBlockedError


def test_should_raise_network_access_blocked_when_test_opens_connection() -> None:
    with pytest.raises(NetworkAccessBlockedError):
        socket.create_connection(("example.com", 443), timeout=1)
