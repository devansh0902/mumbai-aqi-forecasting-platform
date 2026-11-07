
from pathlib import Path
import sys

from datetime import datetime, timedelta, timezone

# Add backend directory to Python's import path.
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.db.session import SessionLocal
from app.services.historical_ingestion import (
    backfill_openaq_location
)


def main():

    print("\n======================================")
    print("   MUMBAI HISTORICAL DATA BACKFILL")
    print("======================================")

    # Define a seven-day historical window.
    datetime_to = datetime.now(timezone.utc)
    datetime_from = datetime_to - timedelta(days=7)

    print("\nStart time:", datetime_from.isoformat())
    print("End time:", datetime_to.isoformat())

    db = SessionLocal()

    try:
        print("\nFetching historical OpenAQ measurements...")

        summary = backfill_openaq_location(
            db=db,
            datetime_from=datetime_from,
            datetime_to=datetime_to,
            location_id=6927,
            page_limit=1000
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
