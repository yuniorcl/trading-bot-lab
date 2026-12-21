import hashlib
import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from tests.fixtures.bars import synthetic_bar
from tests.fixtures.csv import csv_row, write_csv
from trading_bot_lab.domain.market_bar import Timeframe
from trading_bot_lab.market_data.calendar import UsEquityCalendar
from trading_bot_lab.market_data.csv_import import BarFileError, import_bar_csv
from trading_bot_lab.market_data.store import (
    PartitionKey,
    StoreError,
    ingest_csv,
    load_bars,
)

THU_0930 = datetime(2026, 3, 5, 14, 30, tzinfo=UTC)
FRI_0930 = datetime(2026, 3, 6, 14, 30, tzinfo=UTC)
FRIDAY = PartitionKey("SYNTHETIC", Timeframe.ONE_MINUTE, "TEST", date(2026, 3, 6))
THURSDAY = PartitionKey("SYNTHETIC", Timeframe.ONE_MINUTE, "TEST", date(2026, 3, 5))


def _rows(start: datetime, count: int, **overrides: object) -> list[str]:
    return [
        csv_row(synthetic_bar(open_at=start + timedelta(minutes=i), **overrides))  # type: ignore[arg-type]
        for i in range(count)
    ]


def _partition(store: Path, key: PartitionKey) -> Path:
    return store / key.relative_path


# --- Ingest and partitions ------------------------------------------------------------------


def test_should_write_one_partition_per_trading_day_when_file_spans_two_days(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    csv_path = write_csv(tmp_path, [*_rows(THU_0930, 3), *_rows(FRI_0930, 2)])
    store = tmp_path / "store"

    result = ingest_csv(csv_path, store, calendar=calendar)

    assert result.new == (THURSDAY, FRIDAY)
    assert result.unchanged == ()
    assert FRIDAY.relative_path == Path(
        "bars/feed=SYNTHETIC/timeframe=1m/symbol=TEST/date=2026-03-06"
    )
    for key in (THURSDAY, FRIDAY):
        assert (_partition(store, key) / "bars.parquet").is_file()
        assert (_partition(store, key) / "manifest.json").is_file()


def test_should_write_nothing_when_file_is_rejected(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    csv_path = write_csv(tmp_path, _rows(FRI_0930, 1), header="wrong,header")
    store = tmp_path / "store"

    with pytest.raises(BarFileError):
        ingest_csv(csv_path, store, calendar=calendar)

    assert not store.exists() or not any(store.rglob("*.parquet"))


def test_should_store_only_valid_bars_when_rows_are_quarantined(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    csv_path = write_csv(tmp_path, [*_rows(FRI_0930, 2), "broken,row"])
    store = tmp_path / "store"

    ingest_csv(csv_path, store, calendar=calendar)

    manifest = json.loads((_partition(store, FRIDAY) / "manifest.json").read_text())
    assert manifest["row_count"] == 2
    assert manifest["import_rows_quarantined"] == 1


def test_should_load_values_equal_to_imported_when_round_tripping(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    rows = [
        *_rows(
            FRI_0930,
            1,
            open=Decimal("5.6527"),
            high=Decimal("5.7"),
            low=Decimal("5.6"),
            close=Decimal("5.65"),
        ),
        *_rows(
            FRI_0930 + timedelta(minutes=1),
            1,
            open=Decimal("0.00002"),
            high=Decimal("0.00003"),
            low=Decimal("0.00001"),
            close=Decimal("0.00002"),
        ),
        *_rows(
            FRI_0930 + timedelta(minutes=2),
            1,
            open=Decimal("12"),
            high=Decimal("12"),
            low=Decimal("12"),
            close=Decimal("12"),
            volume=9_000_000_000,
        ),
    ]
    csv_path = write_csv(tmp_path, rows)
    store = tmp_path / "store"
    delay = timedelta(seconds=2)

    ingest_csv(csv_path, store, availability_delay=delay, calendar=calendar)
    loaded = load_bars(
        store,
        symbol="TEST",
        timeframe=Timeframe.ONE_MINUTE,
        feed="SYNTHETIC",
        first_day=date(2026, 3, 6),
        last_day=date(2026, 3, 6),
        calendar=calendar,
    )

    imported = import_bar_csv(csv_path, availability_delay=delay, calendar=calendar)
    assert loaded.bars == imported.bars


def test_should_refuse_ingest_before_writing_when_price_has_more_than_eight_decimals(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    precise = _rows(
        FRI_0930 + timedelta(minutes=1),
        1,
        open=Decimal("2.123456789"),
        high=Decimal("2.25"),
        low=Decimal("2.05"),
        close=Decimal("2.20"),
    )
    csv_path = write_csv(tmp_path, [*_rows(THU_0930, 1), *precise])
    store = tmp_path / "store"

    with pytest.raises(StoreError, match=r"2\.123456789"):
        ingest_csv(csv_path, store, calendar=calendar)

    assert not any(store.rglob("*.parquet")) if store.exists() else True


def test_should_describe_partition_when_writing_manifest(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    csv_path = write_csv(tmp_path, [*_rows(FRI_0930, 3), "broken,row"])
    store = tmp_path / "store"

    ingest_csv(csv_path, store, availability_delay=timedelta(seconds=2), calendar=calendar)

    partition = _partition(store, FRIDAY)
    manifest = json.loads((partition / "manifest.json").read_text())
    assert manifest == {
        "store_format": "bar-store/1",
        "source_file": "bars.csv",
        "source_sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
        "source_format": "bar-csv/1",
        "parquet_sha256": hashlib.sha256((partition / "bars.parquet").read_bytes()).hexdigest(),
        "row_count": 3,
        "feed": "SYNTHETIC",
        "timeframe": "1m",
        "symbol": "TEST",
        "trading_day": "2026-03-06",
        "availability_delay_seconds": "2",
        "coverage": {
            "premarket_bars": 0,
            "regular_bars": 3,
            "after_hours_bars": 0,
            "expected_regular_bars": 390,
            "gap_count": 1,
        },
        "import_rows_quarantined": 1,
    }


# --- Immutability ------------------------------------------------------------------------------


def _snapshot(store: Path) -> dict[str, tuple[bytes, int]]:
    return {
        path.relative_to(store).as_posix(): (path.read_bytes(), path.stat().st_mtime_ns)
        for path in sorted(store.rglob("*"))
        if path.is_file()
    }


def test_should_report_unchanged_and_modify_nothing_when_reingesting_same_file(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    csv_path = write_csv(tmp_path, [*_rows(THU_0930, 2), *_rows(FRI_0930, 2)])
    store = tmp_path / "store"
    ingest_csv(csv_path, store, calendar=calendar)
    before = _snapshot(store)

    result = ingest_csv(csv_path, store, calendar=calendar)

    assert (result.new, result.unchanged) == ((), (THURSDAY, FRIDAY))
    assert _snapshot(store) == before


def test_should_refuse_whole_ingest_when_existing_partition_differs(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    store = tmp_path / "store"
    ingest_csv(write_csv(tmp_path, _rows(FRI_0930, 2), name="first.csv"), store, calendar=calendar)
    before = _snapshot(store)
    changed = _rows(FRI_0930, 2, close=Decimal("2.15"))
    second = write_csv(tmp_path, [*_rows(THU_0930, 1), *changed], name="second.csv")

    with pytest.raises(StoreError, match="date=2026-03-06"):
        ingest_csv(second, store, calendar=calendar)

    assert _snapshot(store) == before
    assert not (store / THURSDAY.relative_path).exists()
    assert not list(store.glob(".staging-*"))


def test_should_write_identical_parquet_when_input_is_identical(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    csv_path = write_csv(tmp_path, _rows(FRI_0930, 30))

    ingest_csv(csv_path, tmp_path / "a", calendar=calendar)
    ingest_csv(csv_path, tmp_path / "b", calendar=calendar)

    relative = FRIDAY.relative_path
    for name in ("bars.parquet", "manifest.json"):
        assert (tmp_path / "a" / relative / name).read_bytes() == (
            tmp_path / "b" / relative / name
        ).read_bytes()


# --- Loading ------------------------------------------------------------------------------------


def test_should_return_same_fingerprint_when_loading_twice_and_change_it_when_data_changes(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    store_a, store_b = tmp_path / "a", tmp_path / "b"
    ingest_csv(write_csv(tmp_path, _rows(FRI_0930, 3), name="a.csv"), store_a, calendar=calendar)
    ingest_csv(
        write_csv(tmp_path, _rows(FRI_0930, 3, volume=7), name="b.csv"), store_b, calendar=calendar
    )
    friday = date(2026, 3, 6)

    first = load_bars(
        store_a,
        symbol="TEST",
        timeframe=Timeframe.ONE_MINUTE,
        feed="SYNTHETIC",
        first_day=friday,
        last_day=friday,
        calendar=calendar,
    )
    again = load_bars(
        store_a,
        symbol="TEST",
        timeframe=Timeframe.ONE_MINUTE,
        feed="SYNTHETIC",
        first_day=friday,
        last_day=friday,
        calendar=calendar,
    )
    other = load_bars(
        store_b,
        symbol="TEST",
        timeframe=Timeframe.ONE_MINUTE,
        feed="SYNTHETIC",
        first_day=friday,
        last_day=friday,
        calendar=calendar,
    )

    assert first.fingerprint == again.fingerprint
    assert first.fingerprint != other.fingerprint
    assert first.partitions == (FRIDAY,)


def test_should_refuse_loading_when_partition_was_modified(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    store = tmp_path / "store"
    ingest_csv(write_csv(tmp_path, _rows(FRI_0930, 2)), store, calendar=calendar)
    parquet = store / FRIDAY.relative_path / "bars.parquet"
    parquet.write_bytes(parquet.read_bytes() + b"tampered")

    with pytest.raises(StoreError, match="date=2026-03-06"):
        load_bars(
            store,
            symbol="TEST",
            timeframe=Timeframe.ONE_MINUTE,
            feed="SYNTHETIC",
            first_day=date(2026, 3, 6),
            last_day=date(2026, 3, 6),
            calendar=calendar,
        )


def test_should_report_missing_trading_days_and_skip_weekends_when_loading_range(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    store = tmp_path / "store"
    ingest_csv(write_csv(tmp_path, _rows(FRI_0930, 2)), store, calendar=calendar)

    loaded = load_bars(
        store,
        symbol="TEST",
        timeframe=Timeframe.ONE_MINUTE,
        feed="SYNTHETIC",
        first_day=date(2026, 3, 5),
        last_day=date(2026, 3, 9),
        calendar=calendar,
    )

    assert loaded.missing_days == (date(2026, 3, 5), date(2026, 3, 9))
    assert {bar.open_at.date() for bar in loaded.bars} == {date(2026, 3, 6)}


def test_should_leave_store_untouched_when_loading(
    tmp_path: Path, calendar: UsEquityCalendar
) -> None:
    store = tmp_path / "store"
    ingest_csv(write_csv(tmp_path, _rows(FRI_0930, 2)), store, calendar=calendar)
    before = _snapshot(store)

    load_bars(
        store,
        symbol="TEST",
        timeframe=Timeframe.ONE_MINUTE,
        feed="SYNTHETIC",
        first_day=date(2026, 3, 6),
        last_day=date(2026, 3, 6),
        calendar=calendar,
    )

    assert _snapshot(store) == before


# --- Path safety ---------------------------------------------------------------------------------


@pytest.mark.parametrize("feed", ["../../escape", "SIP/x", ".."])
def test_should_refuse_ingest_without_writing_when_feed_is_not_a_safe_name(
    tmp_path: Path, calendar: UsEquityCalendar, feed: str
) -> None:
    row = csv_row(synthetic_bar(open_at=FRI_0930)).replace(",SYNTHETIC", f",{feed}")
    csv_path = write_csv(tmp_path, [row])
    store = tmp_path / "deep" / "store"

    with pytest.raises(StoreError, match="feed"):
        ingest_csv(csv_path, store, calendar=calendar)

    assert not any(path.suffix == ".parquet" for path in tmp_path.rglob("*"))


@pytest.mark.parametrize(("symbol", "feed"), [("TEST", "../SYNTHETIC"), ("../TEST", "SYNTHETIC")])
def test_should_refuse_loading_when_symbol_or_feed_is_not_a_safe_name(
    tmp_path: Path, calendar: UsEquityCalendar, symbol: str, feed: str
) -> None:
    with pytest.raises(StoreError):
        load_bars(
            tmp_path,
            symbol=symbol,
            timeframe=Timeframe.ONE_MINUTE,
            feed=feed,
            first_day=date(2026, 3, 6),
            last_day=date(2026, 3, 6),
            calendar=calendar,
        )
