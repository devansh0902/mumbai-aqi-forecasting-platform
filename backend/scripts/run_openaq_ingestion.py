from app.db.session import SessionLocal
from app.services.ingestion import ingest_openaq_location


def main():
    print("\n======================================")
    print("   MUMBAI AQI DATA INGESTION")
    print("======================================")

    # Create a database session.
    db = SessionLocal()

    try:
        print("\nConnecting to OpenAQ and fetching readings...")

        # Call our ingestion service.
        summary = ingest_openaq_location(
            db=db,
            location_id=6927
        )

        print("\n========== INGESTION SUMMARY ==========")
        print("OpenAQ Location ID:", summary["location_id"])
        print("Readings retrieved:", summary["retrieved"])
        print("New readings inserted:", summary["inserted"])
        print("Duplicate readings skipped:", summary["duplicates"])
        print("Invalid readings rejected:", summary["rejected"])

        print("\nIngestion completed successfully!")

    except Exception as error:
        print("\nINGESTION FAILED!")
        print("Error:", error)

    finally:
        # Always close the database session.
        db.close()
        print("\nDatabase session closed.")


if __name__ == "__main__":
    main()