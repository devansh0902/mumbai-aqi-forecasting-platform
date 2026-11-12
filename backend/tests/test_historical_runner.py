import argparse

import pytest

from scripts import run_openaq_historical
from scripts.run_openaq_historical import (
    backfill_date_range,
    parse_args,
    parse_iso_datetime,
)


def test_parse_iso_datetime_normalizes_offset_to_utc():
    parsed = parse_iso_datetime("2026-11-10T15:00:00+05:30")

    assert parsed.isoformat() == "2026-11-10T09:30:00+00:00"


def test_parse_iso_datetime_requires_timezone():
    with pytest.raises(argparse.ArgumentTypeError, match="timezone"):
        parse_iso_datetime("2026-11-10T15:00:00")


def test_parse_args_accepts_explicit_range():
    args = parse_args([
        "--start",
        "2025-02-18T20:15:00Z",
        "--end",
        "2025-02-19T20:15:00Z",
    ])

    assert args.start.isoformat() == "2025-02-18T20:15:00+00:00"
    assert args.end.isoformat() == "2025-02-19T20:15:00+00:00"


def test_parse_args_requires_both_range_bounds():
    with pytest.raises(SystemExit):
        parse_args(["--start", "2025-02-18T20:15:00Z"])


def test_parse_args_rejects_reversed_range():
    with pytest.raises(SystemExit):
        parse_args([
            "--start",
            "2025-02-20T00:00:00Z",
            "--end",
            "2025-02-19T00:00:00Z",
        ])


def test_backfill_date_range_splits_and_aggregates_windows(monkeypatch):
    calls = []

    def fake_backfill(db, datetime_from, datetime_to, location_id, page_limit):
        calls.append((datetime_from, datetime_to))
        return {
            "sensors_checked": 2,
            "retrieved": 3,
            "inserted": 1,
            "duplicates": 2,
            "rejected": 0,
            "skipped_sensors": 1,
        }

    monkeypatch.setattr(
        run_openaq_historical,
        "backfill_openaq_location",
        fake_backfill,
    )
    start = parse_iso_datetime("2025-01-01T00:00:00Z")
    end = parse_iso_datetime("2025-01-06T00:00:00Z")

    totals = backfill_date_range(
        db=object(),
        datetime_from=start,
        datetime_to=end,
        chunk_days=2,
    )

    assert calls == [
        (start, parse_iso_datetime("2025-01-03T00:00:00Z")),
        (
            parse_iso_datetime("2025-01-03T00:00:00Z"),
            parse_iso_datetime("2025-01-05T00:00:00Z"),
        ),
        (parse_iso_datetime("2025-01-05T00:00:00Z"), end),
    ]
    assert totals == {
        "location_id": 6927,
        "sensors_checked": 6,
        "retrieved": 9,
        "inserted": 3,
        "duplicates": 6,
        "rejected": 0,
        "skipped_sensors": 3,
    }


def test_parse_args_rejects_nonpositive_chunk_size():
    with pytest.raises(SystemExit):
        parse_args(["--chunk-days", "0"])
