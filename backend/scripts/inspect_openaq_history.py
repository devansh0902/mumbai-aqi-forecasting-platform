import os
from pathlib import Path
from datetime import datetime, timedelta, timezone

import httpx
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]

load_dotenv(BACKEND_DIR / ".env")

API_KEY = os.getenv("OPENAQ_API_KEY")

BASE_URL = "https://api.openaq.org/v3"
LOCATION_ID = 6927

HEADERS = {
    "X-API-Key": API_KEY
}


def inspect_history():

    if not API_KEY:
        raise RuntimeError("OPENAQ_API_KEY is missing")

    # Define a seven-day UTC inspection window.
    end_time = datetime.now(timezone.utc)
    start_time = end_time - timedelta(days=7)

    params = {
        "datetime_from": start_time.isoformat(),
        "datetime_to": end_time.isoformat(),
        "limit": 100,
        "page": 1
    }

    with httpx.Client(
        headers=HEADERS,
        timeout=30
    ) as client:

        # Fetch location and sensor information.
        location_url = f"{BASE_URL}/locations/{LOCATION_ID}"

        response = client.get(location_url)
        response.raise_for_status()

        location = response.json()["results"][0]

        print("\n========== LOCATION ==========")
        print("Station:", location.get("name"))
        print("Location ID:", LOCATION_ID)

        # Inspect historical data for PM2.5 and PM10 sensors.
        for sensor in location.get("sensors", []):

            parameter = sensor.get("parameter", {}) or {}
            pollutant = parameter.get("name", "").lower()

            if pollutant not in ["pm25", "pm2.5", "pm10"]:
                continue

            sensor_id = sensor["id"]

            print("\n========== SENSOR ==========")
            print("Sensor ID:", sensor_id)
            print("Pollutant:", parameter.get("displayName"))
            print("Unit:", parameter.get("units"))

            history_url = (
                f"{BASE_URL}/sensors/{sensor_id}/measurements"
            )

            history_response = client.get(
                history_url,
                params=params
            )

            history_response.raise_for_status()

            data = history_response.json()
            readings = data.get("results", [])
            meta = data.get("meta", {})

            print("Readings in first page:", len(readings))
            print("API reported total:", meta.get("found"))
            print("Page:", meta.get("page"))
            print("Page limit:", meta.get("limit"))

            if readings:
                first = readings[0]
                period = first.get("period") or {}
                datetime_from = period.get("datetimeFrom") or {}

                print("Sample value:", first.get("value"))
                print(
                    "Sample timestamp:",
                    datetime_from.get("utc")
                )
            else:
                print("No historical readings in this period.")

    print("\n========== INSPECTION COMPLETE ==========")


if __name__ == "__main__":
    inspect_history()