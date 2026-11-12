import os
from pathlib import Path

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

        # Inspect available historical dates for PM2.5 and PM10 sensors.
        for sensor in location.get("sensors", []):

            parameter = sensor.get("parameter", {}) or {}
            pollutant = parameter.get("name", "").lower()

            if pollutant not in ["pm25", "pm2.5", "pm10"]:
                continue

            sensor_id = sensor["id"]

            sensor_response = client.get(
                f"{BASE_URL}/sensors/{sensor_id}"
            )
            sensor_response.raise_for_status()
            sensor_results = sensor_response.json().get("results", [])

            if not sensor_results:
                raise ValueError(
                    f"OpenAQ returned no metadata for sensor {sensor_id}."
                )

            sensor_metadata = sensor_results[0]
            first = sensor_metadata.get("datetimeFirst") or {}
            last = sensor_metadata.get("datetimeLast") or {}

            print("\n========== SENSOR ==========")
            print("Sensor ID:", sensor_id)
            print("Pollutant:", parameter.get("displayName"))
            print("Unit:", parameter.get("units"))
            print(
                "First available UTC reading:",
                first.get("utc") or "unknown",
            )
            print(
                "Latest available UTC reading:",
                last.get("utc") or "unknown",
            )

    print("\n========== INSPECTION COMPLETE ==========")


if __name__ == "__main__":
    inspect_history()