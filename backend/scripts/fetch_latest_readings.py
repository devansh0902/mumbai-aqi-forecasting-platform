import os
import httpx
from dotenv import load_dotenv


load_dotenv()

API_KEY = os.getenv("OPENAQ_API_KEY")

if not API_KEY:
    raise RuntimeError("OPENAQ_API_KEY is missing")

LOCATION_ID = 6927

BASE_URL = "https://api.openaq.org/v3"

HEADERS = {
    "X-API-Key": API_KEY
}


def fetch_latest_readings():

    with httpx.Client(
        headers=HEADERS,
        timeout=30
    ) as client:

        # First retrieve station sensor information
        location_url = f"{BASE_URL}/locations/{LOCATION_ID}"

        location_response = client.get(location_url)
        location_response.raise_for_status()

        location = location_response.json()["results"][0]

        # Create a dictionary connecting sensor IDs to pollutant details
        sensor_details = {}

        for sensor in location.get("sensors", []):

            parameter = sensor.get("parameter", {})

            pollutant = parameter.get("name", "").lower()

            if pollutant in ["pm25", "pm10"]:

                sensor_details[sensor["id"]] = {
                    "pollutant": parameter.get("displayName"),
                    "parameter": pollutant,
                    "unit": parameter.get("units")
                }

        # Retrieve latest observations for this station
        latest_url = f"{BASE_URL}/locations/{LOCATION_ID}/latest"

        latest_response = client.get(
            latest_url,
            params={"limit": 100}
        )

        latest_response.raise_for_status()

        latest_data = latest_response.json()

        print("\n========== LATEST MUMBAI READINGS ==========")

        count = 0

        for reading in latest_data.get("results", []):

            sensor_id = reading.get("sensorsId")

            if sensor_id not in sensor_details:
                continue

            details = sensor_details[sensor_id]

            print("\nPollutant:", details["pollutant"])
            print("Value:", reading.get("value"))
            print("Unit:", details["unit"])
            print("Sensor ID:", sensor_id)
            print("Recorded at:", reading.get("datetime", {}).get("local"))

            count += 1

        if count == 0:
            print("No latest PM2.5 or PM10 readings found.")

        print("\nTotal readings retrieved:", count)


if __name__ == "__main__":
    fetch_latest_readings()