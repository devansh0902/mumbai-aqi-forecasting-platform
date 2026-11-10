
import argparse
import sys
from pathlib import Path

from datetime import datetime, timedelta, timezone

# Add backend directory to Python's import path.
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.db.session import SessionLocal
from app.services.historical_ingestion import (
    backfill_openaq_location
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

    args = parser.parse_args(argv)

    if (args.start is None) != (args.end is None):
        parser.error("--start and --end must be provided together.")

    if args.start is not None and args.start >= args.end:
        parser.error("--start must be earlier than --end.")

    return args


def main():
    args = parse_args()
    datetime_to = args.end or datetime.now(timezone.utc)
    datetime_from = args.start or datetime_to - timedelta(days=7)

    print("\n======================================")
    print("   MUMBAI HISTORICAL DATA BACKFILL")
    print("======================================")
    print("\nStart time (inclusive):", datetime_from.isoformat())
    print("End time (exclusive):", datetime_to.isoformat())

    db = SessionLocal()

    try:
        print("\nFetching historical OpenAQ measurements...")

        summary = backfill_openaq_location(
            db=db,
            datetime_from=datetime_from,
            datetime_to=datetime_to,
            location_id=6927,
            page_limit=1000,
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
