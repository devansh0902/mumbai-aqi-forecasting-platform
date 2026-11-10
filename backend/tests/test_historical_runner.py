import argparse

import pytest

from scripts.run_openaq_historical import parse_args, parse_iso_datetime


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
