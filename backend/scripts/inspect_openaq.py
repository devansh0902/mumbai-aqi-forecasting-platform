import os

import httpx
from dotenv import load_dotenv


# Load environment variables from backend/.env
load_dotenv()

API_KEY = os.getenv("OPENAQ_API_KEY")

if not API_KEY:
    raise RuntimeError(
        "OPENAQ_API_KEY is missing from your .env file"
    )


# Colaba, Mumbai - MPCB
LOCATION_ID = 6927

URL = f"https://api.openaq.org/v3/locations/{LOCATION_ID}"

HEADERS = {
    "X-API-Key": API_KEY
}


def inspect_location():

    print("Connecting to OpenAQ...")

    response = httpx.get(
        URL,
        headers=HEADERS,
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    results = data.get("results", [])

    if not results:
        print("No location information returned.")
        return

    location = results[0]

    print("\n========== STATION DETAILS ==========")

    print("Station:", location.get("name"))
    print("OpenAQ Location ID:", location.get("id"))
    print("Timezone:", location.get("timezone"))
    print("Owner:", location.get("owner", {}).get("name"))
    print("Provider:", location.get("provider", {}).get("name"))

    coordinates = location.get("coordinates", {})

    print("Latitude:", coordinates.get("latitude"))
    print("Longitude:", coordinates.get("longitude"))

    print("\n========== AVAILABLE SENSORS ==========")

    sensors = location.get("sensors", [])

    if not sensors:
        print("No sensors found.")
        return

    for sensor in sensors:

        parameter = sensor.get("parameter", {})

        print("\nSensor ID:", sensor.get("id"))
        print("Pollutant:", parameter.get("displayName"))
        print("Parameter name:", parameter.get("name"))
        print("Unit:", parameter.get("units"))

    print("\n========== INSPECTION COMPLETE ==========")


if __name__ == "__main__":
    inspect_location()