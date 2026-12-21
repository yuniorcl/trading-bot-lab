"""Download historical bars page by page, storing the exact bytes and a manifest.

Fail closed: anything that is not a well-formed 200 page stops the download, after the
bounded retries of the policy below. Pages already received are kept and the manifest
says `incomplete`; a converter refuses such a download.
"""

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from trading_bot_lab.market_data.alpaca.client import (
    BARS_ENDPOINT,
    AlpacaCredentials,
    AlpacaError,
    BarRequest,
    HttpResponse,
    HttpTransport,
    TransportError,
)

MANIFEST_FILE = "manifest.json"
STATUS_COMPLETE = "complete"
STATUS_INCOMPLETE = "incomplete"
RATE_LIMIT_RETRIES = 5
RATE_LIMIT_DEFAULT_WAIT_SECONDS = 60
SERVER_ERROR_RETRIES = 3
ERROR_BODY_CHARS = 500


class DownloadError(AlpacaError):
    """The download stopped; the manifest says `incomplete`."""


@dataclass(frozen=True, slots=True)
class DownloadResult:
    out_dir: Path
    pages: int


def download_bars(
    request: BarRequest,
    credentials: AlpacaCredentials,
    transport: HttpTransport,
    out_dir: Path,
    *,
    sleep: Callable[[float], None],
    now: Callable[[], datetime],
) -> DownloadResult:
    out_dir.mkdir(parents=True, exist_ok=False)
    started_at = now()
    pages: list[dict[str, str]] = []
    try:
        _fetch_all_pages(request, credentials, transport, out_dir, pages, sleep, now)
    except AlpacaError as error:
        reason = credentials.redact(str(error))
        _write_manifest(out_dir, request, pages, started_at, now(), reason)
        raise DownloadError(reason) from None
    _write_manifest(out_dir, request, pages, started_at, now(), None)
    return DownloadResult(out_dir=out_dir, pages=len(pages))


def _fetch_all_pages(
    request: BarRequest,
    credentials: AlpacaCredentials,
    transport: HttpTransport,
    out_dir: Path,
    pages: list[dict[str, str]],
    sleep: Callable[[float], None],
    now: Callable[[], datetime],
) -> None:
    seen_tokens: set[str] = set()
    page_token: str | None = None
    while True:
        response = _get_with_retries(transport, request.url(page_token), credentials, sleep, now)
        next_token = _next_page_token(response.body)
        file_name = f"page-{len(pages) + 1:04d}.json"
        (out_dir / file_name).write_bytes(response.body)
        pages.append({"file": file_name, "sha256": hashlib.sha256(response.body).hexdigest()})
        if next_token is None:
            return
        if next_token in seen_tokens:
            raise AlpacaError(f"repeated next_page_token after page {len(pages)}")
        seen_tokens.add(next_token)
        page_token = next_token


def _get_with_retries(
    transport: HttpTransport,
    url: str,
    credentials: AlpacaCredentials,
    sleep: Callable[[float], None],
    now: Callable[[], datetime],
) -> HttpResponse:
    rate_limited = 0
    failures = 0
    while True:
        try:
            response = transport.get(url, credentials.headers())
        except TransportError as error:
            failures = _retry_or_raise(failures, str(error), sleep)
            continue
        if response.status == 200:
            return response
        if response.status == 429:
            if rate_limited >= RATE_LIMIT_RETRIES:
                raise AlpacaError(_describe(response, "rate limit persists"))
            rate_limited += 1
            sleep(_rate_limit_wait(response, now()))
            continue
        if response.status >= 500:
            failures = _retry_or_raise(failures, _describe(response, "server error"), sleep)
            continue
        raise AlpacaError(_describe(response, "request refused"))


def _retry_or_raise(failures: int, reason: str, sleep: Callable[[float], None]) -> int:
    if failures >= SERVER_ERROR_RETRIES:
        raise AlpacaError(f"{reason} (gave up after {SERVER_ERROR_RETRIES} retries)")
    sleep(2 ** (failures + 1))
    return failures + 1


def _rate_limit_wait(response: HttpResponse, current: datetime) -> float:
    reset = response.headers.get("x-ratelimit-reset")
    if reset is None or not reset.isdigit():
        return RATE_LIMIT_DEFAULT_WAIT_SECONDS
    return max(1, int(reset) - int(current.timestamp()))


def _describe(response: HttpResponse, what: str) -> str:
    body = response.body[:ERROR_BODY_CHARS].decode("utf-8", errors="replace")
    return f"HTTP {response.status} ({what}): {body}"


def _next_page_token(body: bytes) -> str | None:
    try:
        data = json.loads(body)
    except ValueError as error:
        raise AlpacaError(f"malformed response: not JSON ({error})") from error
    if not isinstance(data, dict) or not isinstance(data.get("bars"), dict):
        raise AlpacaError("malformed response: expected an object with a `bars` object")
    if "next_page_token" not in data:
        raise AlpacaError("malformed response: `next_page_token` is missing")
    token = data["next_page_token"]
    if token is not None and not (isinstance(token, str) and token):
        raise AlpacaError("malformed response: `next_page_token` must be a string or null")
    return token


def _write_manifest(
    out_dir: Path,
    request: BarRequest,
    pages: list[dict[str, str]],
    started_at: datetime,
    finished_at: datetime,
    error: str | None,
) -> None:
    manifest = {
        "provider": "alpaca",
        "endpoint": BARS_ENDPOINT,
        "params": request.params(),
        "pages": pages,
        "started_at": started_at.astimezone(UTC).isoformat(),
        "finished_at": finished_at.astimezone(UTC).isoformat(),
        "status": STATUS_INCOMPLETE if error else STATUS_COMPLETE,
        "error": error,
    }
    with (out_dir / MANIFEST_FILE).open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
