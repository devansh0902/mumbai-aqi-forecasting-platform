
import os
import csv
import time
import httpx

from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv


# 1. Load environment variables
load_dotenv()

API_KEY = os.getenv("OPENAQ_API_KEY")

BASE_URL = "https://api.openaq.org/v3"

HEADERS = {
    "X-API-Key": API_KEY
}

MUMBAI_BBOX = "72.75,18.85,73.05,19.30"

DAYS_TO_CHECK = 30
PAGE_LIMIT = 1000

# CSV output location
OUTPUT_DIR = os.path.join("data")
OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "mumbai_sensor_coverage.csv"
)


# 2. Discover OpenAQ locations
def discover_locations(client):

    response = client.get(
        f"{BASE_URL}/locations",
        params={
            "bbox": MUMBAI_BBOX,
            "iso": "IN",
            "limit": 1000,
            "page": 1
        }
    )

    response.raise_for_status()

    return response.json().get("results", [])


# 3. Check historical data for a sensor
def check_sensor_history(
    client,
    sensor_id,
    start_time,
    end_time
):

    response = client.get(
        f"{BASE_URL}/sensors/{sensor_id}/hours",
        params={
            "datetime_from": start_time.isoformat(),
            "datetime_to": end_time.isoformat(),
            "limit": PAGE_LIMIT,
            "page": 1
        }
    )

    response.raise_for_status()

    results = response.json().get("results", [])

    timestamps = []

    for reading in results:

        period = reading.get("period") or {}

        datetime_from = period.get("datetimeFrom") or {}

        timestamp = datetime_from.get("utc")

        if timestamp:
            timestamps.append(timestamp)

    return len(results), timestamps


# 4. Save sensor information into CSV
def save_coverage_csv(coverage_results):

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    fieldnames = [
        "location_id",
        "location_name",
        "locality",
        "latitude",
        "longitude",
        "owner",
        "provider",
        "sensor_id",
        "pollutant",
        "unit",
        "records",
        "first_record",
        "latest_record",
        "status"
    ]

    with open(
        OUTPUT_FILE,
        mode="w",
        newline="",
        encoding="utf-8-sig"
    ) as csv_file:

        writer = csv.DictWriter(
            csv_file,
            fieldnames=fieldnames
        )

        writer.writeheader()

        writer.writerows(coverage_results)

    print("\nCSV file successfully created!")
    print("File location:", OUTPUT_FILE)


# 5. Main program
def main():

    if not API_KEY:
        raise RuntimeError(
            "OPENAQ_API_KEY is missing from your .env file"
        )

    end_time = datetime.now(timezone.utc)

    start_time = end_time - timedelta(
        days=DAYS_TO_CHECK
    )

    coverage_results = []

    print("\n======================================")
    print(" MUMBAI SENSOR DATA COVERAGE CHECK")
    print("======================================")

    print("Checking the last", DAYS_TO_CHECK, "days")

    with httpx.Client(
        headers=HEADERS,
        timeout=30
    ) as client:

        locations = discover_locations(client)

        print("Locations discovered:", len(locations))

        for location in locations:

            location_id = location.get("id")
            location_name = location.get("name")

            coordinates = location.get("coordinates") or {}
            owner = location.get("owner") or {}
            provider = location.get("provider") or {}

            sensors = location.get("sensors", [])

            for sensor in sensors:

                parameter = sensor.get("parameter") or {}

                pollutant = parameter.get("name", "").lower()

                if pollutant not in ["pm25", "pm2.5", "pm10"]:
                    continue

                sensor_id = sensor.get("id")

                unit = parameter.get("units")

                print(
                    f"\nChecking {location_name} "
                    f"| {pollutant.upper()} "
                    f"| Sensor {sensor_id}"
                )

                try:

                    count, timestamps = check_sensor_history(
                        client,
                        sensor_id,
                        start_time,
                        end_time
                    )

                    if timestamps:
                        first_record = min(timestamps)
                        latest_record = max(timestamps)
                    else:
                        first_record = ""
                        latest_record = ""

                    status = (
                        "DATA AVAILABLE"
                        if count > 0
                        else "NO DATA"
                    )

                    coverage_results.append({

                        "location_id": location_id,
                        "location_name": location_name,
                        "locality": location.get("locality"),
                        "latitude": coordinates.get("latitude"),
                        "longitude": coordinates.get("longitude"),
                        "owner": owner.get("name"),
                        "provider": provider.get("name"),
                        "sensor_id": sensor_id,
                        "pollutant": pollutant.upper(),
                        "unit": unit,
                        "records": count,
                        "first_record": first_record,
                        "latest_record": latest_record,
                        "status": status

                    })

                    print("Records:", count)
                    print("Status:", status)

                except httpx.HTTPError as error:

                    print("Request failed:", error)

                    coverage_results.append({

                        "location_id": location_id,
                        "location_name": location_name,
                        "locality": location.get("locality"),
                        "latitude": coordinates.get("latitude"),
                        "longitude": coordinates.get("longitude"),
                        "owner": owner.get("name"),
                        "provider": provider.get("name"),
                        "sensor_id": sensor_id,
                        "pollutant": pollutant.upper(),
                        "unit": unit,
                        "records": 0,
                        "first_record": "",
                        "latest_record": "",
                        "status": "REQUEST FAILED"

                    })

                time.sleep(0.25)

    # 6. Print final summary
    print("\n======================================")
    print("       COVERAGE SUMMARY")
    print("======================================")

    available = sum(
        1 for result in coverage_results
        if result["status"] == "DATA AVAILABLE"
    )

    unavailable = sum(
        1 for result in coverage_results
        if result["status"] == "NO DATA"
    )

    failed = sum(
        1 for result in coverage_results
        if result["status"] == "REQUEST FAILED"
    )

    print("Total sensors checked:", len(coverage_results))
    print("Sensors with data:", available)
    print("Sensors without data:", unavailable)
    print("Request failures:", failed)

    # 7. Export CSV
    save_coverage_csv(coverage_results)

    print("\nCOVERAGE CHECK COMPLETED")


if __name__ == "__main__":
    main()
