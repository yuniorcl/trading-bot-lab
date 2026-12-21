import hashlib
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tests.fixtures.alpaca import FAKE_ENV, ScriptedTransport, bar_json, ok, page_body, status
from trading_bot_lab.domain.market_bar import Timeframe
from trading_bot_lab.market_data.alpaca.client import BarRequest, credentials_from_env
from trading_bot_lab.market_data.alpaca.convert import ConversionError, convert_download
from trading_bot_lab.market_data.alpaca.download import DownloadError, download_bars
from trading_bot_lab.market_data.calendar import UsEquityCalendar

REQUEST = BarRequest(
    symbols=("WXYZ", "ABCD"),
    timeframe=Timeframe.ONE_MINUTE,
    start=datetime(2026, 3, 6, 13, 0, tzinfo=UTC),
    end=datetime(2026, 3, 6, 21, 0, tzinfo=UTC),
)
NOW = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)
HEADER = "symbol,timeframe,open_at_utc,open,high,low,close,volume,feed"


def _raw(tmp_path: Path, *bodies: bytes, name: str = "raw") -> Path:
    out_dir = tmp_path / name
    download_bars(
        REQUEST,
        credentials_from_env(FAKE_ENV),
        ScriptedTransport([ok(body) for body in bodies]),
        out_dir,
        sleep=lambda _seconds: None,
        now=lambda: NOW,
    )
    return out_dir


def _csv_lines(out_dir: Path, raw_dir: Path) -> list[str]:
    return (out_dir / f"{raw_dir.name}.csv").read_text(encoding="utf-8").splitlines()


def test_should_write_exact_prices_when_converting(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    raw_dir = _raw(tmp_path, page_body({"ABCD": [bar_json("2026-03-06T14:30:00Z")]}, None))
    out_dir = tmp_path / "canonical"

    convert_download(raw_dir, out_dir, calendar=calendar)

    assert _csv_lines(out_dir, raw_dir) == [
        HEADER,
        "ABCD,1m,2026-03-06T14:30:00+00:00,2.1,2.25,2.05,2.2,15000,SIP",
    ]


def test_should_write_plain_notation_when_price_is_tiny(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    bar = bar_json("2026-03-06T14:30:00Z", o="2e-05", h="3E-5", low="1e-05", c="0.00002")
    raw_dir = _raw(tmp_path, page_body({"ABCD": [bar]}, None))

    convert_download(raw_dir, tmp_path / "canonical", calendar=calendar)

    row = _csv_lines(tmp_path / "canonical", raw_dir)[1]
    assert row.split(",")[3:7] == ["0.00002", "0.00003", "0.00001", "0.00002"]


def test_should_accept_nanosecond_timestamp_when_fraction_is_zero(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    raw_dir = _raw(
        tmp_path, page_body({"ABCD": [bar_json("2026-03-06T14:30:00.000000000Z")]}, None)
    )

    convert_download(raw_dir, tmp_path / "canonical", calendar=calendar)

    assert "2026-03-06T14:30:00+00:00" in _csv_lines(tmp_path / "canonical", raw_dir)[1]


@pytest.mark.parametrize(
    ("bar", "fragment"),
    [
        (bar_json("2026-03-06T14:30:00Z", v="100.5"), "v"),
        (bar_json("2026-03-06T14:30:00Z", c='"2.2"'), "c"),
        (bar_json("2026-03-06T14:30:00Z", h="null"), "h"),
        ('{"t":"2026-03-06T14:30:00Z","o":2.1,"h":2.2,"c":2.2,"v":1}', "l"),
        (bar_json("2026-03-06T14:30:00.5Z"), "t"),
        (bar_json("yesterday"), "t"),
    ],
)
def test_should_fail_naming_page_and_bar_when_bar_cannot_be_represented(
    tmp_path: Path, calendar: UsEquityCalendar, bar: str, fragment: str
) -> None:
    good = bar_json("2026-03-06T14:31:00Z")
    raw_dir = _raw(tmp_path, page_body({"ABCD": [good, bar]}, None))

    with pytest.raises(ConversionError, match=rf"page-0001.json.*ABCD\[1\].*{fragment}"):
        convert_download(raw_dir, tmp_path / "canonical", calendar=calendar)

    assert not (tmp_path / "canonical").exists()


def test_should_keep_market_rule_violations_for_the_importer(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    bad_high = bar_json("2026-03-06T14:31:00Z", h="2.0")
    raw_dir = _raw(
        tmp_path, page_body({"ABCD": [bar_json("2026-03-06T14:30:00Z"), bad_high]}, None)
    )

    result = convert_download(raw_dir, tmp_path / "canonical", calendar=calendar)

    assert len(result.bars) == 1
    assert "OHLC inconsistent" in result.quarantined[0].reason


def test_should_refuse_conversion_when_download_is_incomplete(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    raw_dir = tmp_path / "raw"
    with pytest.raises(DownloadError):
        download_bars(
            REQUEST,
            credentials_from_env(FAKE_ENV),
            ScriptedTransport([ok(page_body({"ABCD": []}, "A")), status(401)]),
            raw_dir,
            sleep=lambda _seconds: None,
            now=lambda: NOW,
        )

    with pytest.raises(ConversionError, match="incomplete"):
        convert_download(raw_dir, tmp_path / "canonical", calendar=calendar)

    assert not (tmp_path / "canonical").exists()


def test_should_refuse_conversion_when_page_was_modified(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    raw_dir = _raw(tmp_path, page_body({"ABCD": [bar_json("2026-03-06T14:30:00Z")]}, None))
    (raw_dir / "page-0001.json").write_bytes(b'{"bars": {}, "next_page_token": null}')

    with pytest.raises(ConversionError, match="SHA-256"):
        convert_download(raw_dir, tmp_path / "canonical", calendar=calendar)


def test_should_sort_rows_and_be_byte_identical_when_converted_twice(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    raw_dir = _raw(
        tmp_path,
        page_body({"WXYZ": [bar_json("2026-03-06T14:31:00Z")]}, "A"),
        page_body({"ABCD": [bar_json("2026-03-06T14:30:00Z")]}, None),
    )

    convert_download(raw_dir, tmp_path / "first", calendar=calendar)
    convert_download(raw_dir, tmp_path / "second", calendar=calendar)

    first = (tmp_path / "first" / "raw.csv").read_bytes()
    assert (
        hashlib.sha256(first).digest()
        == hashlib.sha256((tmp_path / "second" / "raw.csv").read_bytes()).digest()
    )
    assert [line.split(",")[0] for line in first.decode().splitlines()[1:]] == ["ABCD", "WXYZ"]


def test_should_write_validation_report_with_gap_next_to_csv(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    open_0930 = datetime(2026, 3, 6, 14, 30, tzinfo=UTC)
    bars = [
        bar_json((open_0930 + timedelta(minutes=i)).strftime("%Y-%m-%dT%H:%M:%SZ"))
        for i in range(390)
        if i != 45
    ]
    raw_dir = _raw(tmp_path, page_body({"ABCD": bars}, None))
    out_dir = tmp_path / "canonical"

    result = convert_download(raw_dir, out_dir, calendar=calendar)

    assert (out_dir / "report.json").exists()
    assert (out_dir / "quarantine.csv").exists()
    day = result.report.days[0]
    assert (day.regular_bars, len(day.gaps)) == (389, 1)
    assert result.report.feeds == ("SIP",)
