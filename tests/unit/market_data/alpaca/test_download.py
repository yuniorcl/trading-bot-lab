import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from tests.fixtures.alpaca import (
    FAKE_ENV,
    FAKE_KEY_ID,
    FAKE_SECRET,
    ScriptedTransport,
    bar_json,
    ok,
    page_body,
    status,
)
from trading_bot_lab.domain.market_bar import Timeframe
from trading_bot_lab.market_data.alpaca.client import (
    BarRequest,
    TransportError,
    credentials_from_env,
)
from trading_bot_lab.market_data.alpaca.download import DownloadError, download_bars

REQUEST = BarRequest(
    symbols=("ABCD", "WXYZ"),
    timeframe=Timeframe.ONE_MINUTE,
    start=datetime(2026, 3, 6, 13, 0, tzinfo=UTC),
    end=datetime(2026, 3, 6, 21, 0, tzinfo=UTC),
)
NOW = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)
PAGE_A = page_body({"ABCD": [bar_json("2026-03-06T14:30:00Z")]}, "A")
PAGE_B = page_body({"ABCD": [bar_json("2026-03-06T14:31:00Z")]}, "B")
LAST = page_body({"WXYZ": [bar_json("2026-03-06T14:30:00Z")]}, None)


class FakeClock:
    def __init__(self) -> None:
        self.sleeps: list[float] = []

    def now(self) -> datetime:
        return NOW

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)


def _download(transport: ScriptedTransport, out_dir: Path, clock: FakeClock | None = None) -> None:
    fake = clock or FakeClock()
    download_bars(
        REQUEST,
        credentials_from_env(FAKE_ENV),
        transport,
        out_dir,
        sleep=fake.sleep,
        now=fake.now,
    )


def _manifest(out_dir: Path) -> dict[str, object]:
    data = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def test_should_follow_tokens_until_null_when_paginating(tmp_path: Path) -> None:
    transport = ScriptedTransport([ok(PAGE_A), ok(PAGE_B), ok(LAST)])
    out_dir = tmp_path / "raw"

    _download(transport, out_dir)

    assert len(transport.requests) == 3
    assert "page_token" not in transport.query(0)
    page_tokens = [transport.query(i)["page_token"] for i in (1, 2)]
    assert page_tokens == ["A", "B"]
    assert [(out_dir / f"page-000{i}.json").read_bytes() for i in (1, 2, 3)] == [
        PAGE_A,
        PAGE_B,
        LAST,
    ]


def test_should_send_credentials_only_in_headers(tmp_path: Path) -> None:
    transport = ScriptedTransport([ok(LAST)])

    _download(transport, tmp_path / "raw")

    url, headers = transport.requests[0]
    assert headers["APCA-API-KEY-ID"] == FAKE_KEY_ID
    assert FAKE_KEY_ID not in url
    assert FAKE_SECRET not in url


def test_should_record_params_and_hashes_when_download_is_complete(tmp_path: Path) -> None:
    out_dir = tmp_path / "raw"

    _download(ScriptedTransport([ok(PAGE_A), ok(LAST)]), out_dir)

    manifest = _manifest(out_dir)
    assert manifest["status"] == "complete"
    assert manifest["error"] is None
    assert manifest["provider"] == "alpaca"
    assert manifest["endpoint"] == "/v2/stocks/bars"
    assert manifest["params"] == REQUEST.params()
    assert manifest["pages"] == [
        {"file": "page-0001.json", "sha256": hashlib.sha256(PAGE_A).hexdigest()},
        {"file": "page-0002.json", "sha256": hashlib.sha256(LAST).hexdigest()},
    ]
    assert manifest["started_at"] == manifest["finished_at"] == "2026-12-21T12:00:00+00:00"


def test_should_fail_when_token_repeats(tmp_path: Path) -> None:
    out_dir = tmp_path / "raw"

    with pytest.raises(DownloadError, match="repeated"):
        _download(ScriptedTransport([ok(PAGE_A), ok(PAGE_A)]), out_dir)

    assert _manifest(out_dir)["status"] == "incomplete"


def test_should_fail_with_status_when_plan_does_not_cover_data(tmp_path: Path) -> None:
    out_dir = tmp_path / "raw"
    forbidden = status(403, b'{"message":"subscription does not permit querying recent SIP data"}')

    with pytest.raises(DownloadError, match="403") as raised:
        _download(ScriptedTransport([forbidden]), out_dir)

    assert "subscription does not permit" in str(raised.value)
    assert _manifest(out_dir)["status"] == "incomplete"


def test_should_keep_first_page_and_mark_incomplete_when_second_page_fails(
    tmp_path: Path,
) -> None:
    out_dir = tmp_path / "raw"

    with pytest.raises(DownloadError, match="401"):
        _download(ScriptedTransport([ok(PAGE_A), status(401)]), out_dir)

    manifest = _manifest(out_dir)
    assert (out_dir / "page-0001.json").read_bytes() == PAGE_A
    assert manifest["status"] == "incomplete"
    assert "401" in str(manifest["error"])
    assert len(manifest["pages"]) == 1  # type: ignore[arg-type]


def test_should_wait_until_reset_and_retry_when_rate_limited(tmp_path: Path) -> None:
    reset = str(int(NOW.timestamp()) + 30)
    clock = FakeClock()
    transport = ScriptedTransport([status(429, headers={"x-ratelimit-reset": reset}), ok(LAST)])

    _download(transport, tmp_path / "raw", clock)

    assert clock.sleeps == [30]
    assert _manifest(tmp_path / "raw")["status"] == "complete"


def test_should_give_up_when_rate_limit_persists(tmp_path: Path) -> None:
    clock = FakeClock()

    with pytest.raises(DownloadError, match="429"):
        _download(ScriptedTransport([status(429)] * 6), tmp_path / "raw", clock)

    assert clock.sleeps == [60] * 5


@pytest.mark.parametrize(
    "failure",
    [status(500), TransportError("connection reset")],
    ids=["server-error", "network-error"],
)
def test_should_give_up_after_three_retries_when_server_keeps_failing(
    tmp_path: Path, failure: object
) -> None:
    clock = FakeClock()
    transport = ScriptedTransport([failure] * 4)  # type: ignore[list-item]

    with pytest.raises(DownloadError):
        _download(transport, tmp_path / "raw", clock)

    assert clock.sleeps == [2, 4, 8]
    assert len(transport.requests) == 4


def test_should_recover_when_server_error_is_transient(tmp_path: Path) -> None:
    _download(ScriptedTransport([status(503), ok(LAST)]), tmp_path / "raw")

    assert _manifest(tmp_path / "raw")["status"] == "complete"


@pytest.mark.parametrize(
    "body",
    [b"not json", b"[]", b'{"bars": {}}', b'{"bars": [], "next_page_token": null}'],
)
def test_should_fail_when_body_is_not_a_bars_page(tmp_path: Path, body: bytes) -> None:
    with pytest.raises(DownloadError, match="malformed"):
        _download(ScriptedTransport([ok(body)]), tmp_path / "raw")

    assert not (tmp_path / "raw" / "page-0001.json").exists()


def test_should_refuse_existing_output_directory(tmp_path: Path) -> None:
    out_dir = tmp_path / "raw"
    out_dir.mkdir()
    transport = ScriptedTransport([])

    with pytest.raises(FileExistsError):
        _download(transport, out_dir)

    assert transport.requests == []


def test_should_never_write_or_raise_credentials(tmp_path: Path) -> None:
    echoing = status(401, f'{{"message":"bad key {FAKE_KEY_ID} {FAKE_SECRET}"}}'.encode())
    complete_dir, failed_dir = tmp_path / "complete", tmp_path / "failed"

    _download(ScriptedTransport([ok(PAGE_A), ok(LAST)]), complete_dir)
    with pytest.raises(DownloadError) as raised:
        _download(ScriptedTransport([echoing]), failed_dir)

    written = b"".join(path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()).decode()
    for secret in (FAKE_KEY_ID, FAKE_SECRET):
        assert secret not in written
        assert secret not in str(raised.value)
