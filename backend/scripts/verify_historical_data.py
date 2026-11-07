
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import text
from app.db.database import engine


def main():

    with engine.connect() as connection:

        print("\n========== DATABASE SUMMARY ==========")

        total = connection.execute(
            text("SELECT COUNT(*) FROM air_quality_readings")
        ).scalar()

        print("Total readings:", total)

        print("\n========== POLLUTANT SUMMARY ==========")

        results = connection.execute(
            text("""
                SELECT
                    pollutant,
                    COUNT(*) AS total_readings,
                    MIN(recorded_at) AS first_reading,
                    MAX(recorded_at) AS latest_reading,
                    MIN(value) AS minimum_value,
                    MAX(value) AS maximum_value,
                    AVG(value) AS average_value
                FROM air_quality_readings
                GROUP BY pollutant
                ORDER BY pollutant
            """)
        ).fetchall()

        for row in results:
            print("\nPollutant:", row.pollutant)
            print("Total readings:", row.total_readings)
            print("First reading:", row.first_reading)
            print("Latest reading:", row.latest_reading)
            print("Minimum:", row.minimum_value)
            print("Maximum:", row.maximum_value)
            print("Average:", round(row.average_value, 2))

        print("\n========== SENSOR SUMMARY ==========")

        sensor_results = connection.execute(
            text("""
                SELECT
                    pollutant,
                    source_sensor_id,
                    COUNT(*) AS total_readings
                FROM air_quality_readings
                GROUP BY pollutant, source_sensor_id
                ORDER BY pollutant, source_sensor_id
            """)
        ).fetchall()

        for row in sensor_results:
            print(
                f"{row.pollutant} | "
                f"Sensor: {row.source_sensor_id} | "
                f"Readings: {row.total_readings}"
            )

        print("\n========== DUPLICATE CHECK ==========")

        duplicates = connection.execute(
            text("""
                SELECT
                    station_id,
                    source_name,
                    source_sensor_id,
                    recorded_at,
                    COUNT(*) AS duplicate_count
                FROM air_quality_readings
                GROUP BY
                    station_id,
                    source_name,
                    source_sensor_id,
                    recorded_at
                HAVING COUNT(*) > 1
            """)
        ).fetchall()

        print("Duplicate groups:", len(duplicates))

        print("\nDATA VERIFICATION COMPLETE")


if __name__ == "__main__":
    main()
