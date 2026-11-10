
import argparse
import sys
from pathlib import Path

from datetime import datetime, timedelta, timezone

# Add backend directory to Python's import path.
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.db.database import engine
from app.db.session import SessionLocal
from app.services.historical_ingestion import (
    backfill_openaq_location
)

SUMMARY_COUNTERS = (
    "sensors_checked",
    "retrieved",
    "inserted",
    "duplicates",
    "rejected",
    "skipped_sensors",
)


def parse_iso_datetime(value):
    """Parse an ISO-8601 timestamp that includes a timezone."""

    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise argparse.ArgumentTypeError(
            "Use an ISO-8601 timestamp, for example 2025-02-18T20:15:00Z."
        ) from error

    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise argparse.ArgumentTypeError(
            "Timestamp must include a timezone, such as Z or +05:30."
        )

    return parsed.astimezone(timezone.utc)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Backfill historical OpenAQ readings for the configured location."
    )
    parser.add_argument(
        "--start",
        type=parse_iso_datetime,
        help="Inclusive ISO-8601 start timestamp; defaults to seven days ago.",
    )
    parser.add_argument(
        "--end",
        type=parse_iso_datetime,
        help="Exclusive ISO-8601 end timestamp; defaults to now.",
    )
    parser.add_argument(
        "--chunk-days",
        type=int,
        default=30,
        help="Maximum days per committed request window (default: 30).",
    )

    args = parser.parse_args(argv)

    if args.chunk_days < 1:
        parser.error("--chunk-days must be a positive integer.")

    if (args.start is None) != (args.end is None):
        parser.error("--start and --end must be provided together.")

    if args.start is not None and args.start >= args.end:
        parser.error("--start must be earlier than --end.")

    return args


def backfill_date_range(db, datetime_from, datetime_to, chunk_days=30):
    """Backfill a range in bounded transactions so completed chunks persist."""

    if chunk_days < 1:
        raise ValueError("chunk_days must be a positive integer.")

    totals = {
        "location_id": 6927,
        **{key: 0 for key in SUMMARY_COUNTERS},
    }
    chunk = timedelta(days=chunk_days)
    window_start = datetime_from

    while window_start < datetime_to:
        window_end = min(window_start + chunk, datetime_to)
        print(
            "\nBackfilling window:",
            window_start.isoformat(),
            "to",
            window_end.isoformat(),
        )
        summary = backfill_openaq_location(
            db=db,
            datetime_from=window_start,
            datetime_to=window_end,
            location_id=6927,
            page_limit=1000,
        )

        for key in SUMMARY_COUNTERS:
            totals[key] += summary[key]

        window_start = window_end

    return totals


def main():
    args = parse_args()
    datetime_to = args.end or datetime.now(timezone.utc)
    datetime_from = args.start or datetime_to - timedelta(days=7)
    engine.echo = False

    print("\n======================================")
    print("   MUMBAI HISTORICAL DATA BACKFILL")
    print("======================================")
    print("\nStart time (inclusive):", datetime_from.isoformat())
    print("End time (exclusive):", datetime_to.isoformat())
    print("Maximum chunk size (days):", args.chunk_days)

    db = SessionLocal()

    try:
        print("\nFetching historical OpenAQ measurements...")

        summary = backfill_date_range(
            db=db,
            datetime_from=datetime_from,
            datetime_to=datetime_to,
            chunk_days=args.chunk_days,
        )

        print("\n========== BACKFILL SUMMARY ==========")
        print("Location ID:", summary["location_id"])
        print("Sensors checked:", summary["sensors_checked"])
        print("Readings retrieved:", summary["retrieved"])
        print("New readings inserted:", summary["inserted"])
        print("Duplicates skipped:", summary["duplicates"])
        print("Invalid readings rejected:", summary["rejected"])
        print("Sensors skipped:", summary["skipped_sensors"])

        print("\nHistorical backfill completed!")

    except Exception as error:
        print("\nHISTORICAL BACKFILL FAILED!")
        print("Error:", error)
        raise

    finally:
        db.close()
        print("\nDatabase session closed.")


if __name__ == "__main__":
    main()
