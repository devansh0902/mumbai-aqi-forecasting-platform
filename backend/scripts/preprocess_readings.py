from pathlib import Path
import sys
import csv
from collections import defaultdict
from datetime import timezone

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent

sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import text
from app.db.database import engine


OUTPUT_DIR = BACKEND_DIR / "data"
OUTPUT_FILE = OUTPUT_DIR / "clean_hourly_readings.csv"


def to_utc_hour(timestamp):
    """Convert a timestamp to its UTC hourly bucket."""

    if timestamp.tzinfo is None:
        raise ValueError("Database returned a timestamp without timezone.")

    timestamp = timestamp.astimezone(timezone.utc)

    return timestamp.replace(
        minute=0,
        second=0,
        microsecond=0
    )


def main():

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Avoid printing every SQL query during this script.
    engine.echo = False

    print("\n======================================")
    print("       HOURLY DATA PREPROCESSING")
    print("======================================")

    query = text("""
        SELECT
            station_id,
            pollutant,
            recorded_at,
            value
        FROM air_quality_readings
        WHERE pollutant IN ('PM2.5', 'PM10')
        ORDER BY station_id, recorded_at
    """)

    with engine.connect() as connection:
        rows = connection.execute(query).fetchall()

    print("\nRaw database readings:", len(rows))

    if not rows:
        print("No readings found. Preprocessing stopped.")
        return

    # Store values by station, pollutant and UTC hour.
    hourly_values = defaultdict(list)

    invalid_rows = 0

    for row in rows:

        try:
            station_id = row.station_id
            pollutant = row.pollutant
            value = float(row.value)
            hour = to_utc_hour(row.recorded_at)

            if value < 0:
                invalid_rows += 1
                continue

            hourly_values[
                (station_id, pollutant, hour)
            ].append(value)

        except (TypeError, ValueError, OverflowError):
            invalid_rows += 1

    # Calculate hourly averages.
    hourly_records = []

    for (station_id, pollutant, hour), values in hourly_values.items():

        hourly_records.append({
            "station_id": station_id,
            "pollutant": pollutant,
            "recorded_at": hour,
            "value": sum(values) / len(values),
            "measurement_count": len(values)
        })

    hourly_records.sort(
        key=lambda item: (
            item["station_id"],
            item["recorded_at"],
            item["pollutant"]
        )
    )

    # Calculate coverage separately for each station and pollutant.
    groups = defaultdict(list)

    for record in hourly_records:
        key = (record["station_id"], record["pollutant"])
        groups[key].append(record)

    print("\n========== HOURLY COVERAGE ==========")

    for (station_id, pollutant), records in sorted(groups.items()):

        first_hour = min(r["recorded_at"] for r in records)
        last_hour = max(r["recorded_at"] for r in records)

        expected_hours = int(
            (last_hour - first_hour).total_seconds() / 3600
        ) + 1

        observed_hours = len(records)
        missing_hours = expected_hours - observed_hours

        completeness = (
            observed_hours / expected_hours * 100
            if expected_hours else 0
        )

        print(f"\nStation: {station_id}")
        print("Pollutant:", pollutant)
        print("Observed hourly buckets:", observed_hours)
        print("Expected hourly buckets:", expected_hours)
        print("Missing hourly buckets:", missing_hours)
        print(f"Completeness: {completeness:.2f}%")

    # Count hours where both pollutants are available.
    paired_hours = defaultdict(set)

    for record in hourly_records:
        paired_hours[
            (record["station_id"], record["recorded_at"])
        ].add(record["pollutant"])

    both_pollutants = sum(
        1 for pollutants in paired_hours.values()
        if {"PM2.5", "PM10"}.issubset(pollutants)
    )

    print("\n========== POLLUTANT OVERLAP ==========")
    print("Hours with both PM2.5 and PM10:", both_pollutants)

    # Export hourly averages.
    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "station_id",
                "pollutant",
                "recorded_at",
                "value",
                "measurement_count"
            ]
        )

        writer.writeheader()

        for record in hourly_records:
            writer.writerow({
                "station_id": record["station_id"],
                "pollutant": record["pollutant"],
                "recorded_at": record["recorded_at"].isoformat(),
                "value": round(record["value"], 3),
                "measurement_count": record["measurement_count"]
            })

    print("\n========== PREPROCESSING SUMMARY ==========")
    print("Valid raw readings:", len(rows) - invalid_rows)
    print("Invalid readings skipped:", invalid_rows)
    print("Hourly records created:", len(hourly_records))
    print("Output file:", OUTPUT_FILE)
    print("\nPREPROCESSING COMPLETED!")


if __name__ == "__main__":
    main()