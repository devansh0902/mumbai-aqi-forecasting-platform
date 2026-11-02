import os
import httpx

from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("OPENAQ_API_KEY")

BASE_URL = "https://api.openaq.org/v3"

HEADERS = {
    "X-API-Key": API_KEY
}

# Exploratory bounding box around Mumbai.
MUMBAI_BBOX = "72.75,18.85,73.05,19.30"

PAGE_LIMIT = 1000


def discover_stations():

    if not API_KEY:
        raise RuntimeError("OPENAQ_API_KEY is missing")

    all_locations = []

    with httpx.Client(
        headers=HEADERS,
        timeout=60
    ) as client:

        page = 1

        while True:

            print(f"\nFetching location page {page}...")

            params = {
                "bbox": MUMBAI_BBOX,
                "iso": "IN",
                "limit": PAGE_LIMIT,
                "page": page
            }

            response = client.get(
                f"{BASE_URL}/locations",
                params=params
            )

            response.raise_for_status()

            data = response.json()
            locations = data.get("results", [])

            if not locations:
                break

            all_locations.extend(locations)

            print("Locations received:", len(locations))

            if len(locations) < PAGE_LIMIT:
                break

            page += 1

    # Find locations that have PM2.5 or PM10 sensors.
    candidates = []

    for location in all_locations:

        supported_sensors = []

        for sensor in location.get("sensors", []):

            parameter = sensor.get("parameter") or {}
            pollutant = parameter.get("name", "").lower()

            if pollutant in ["pm25", "pm2.5", "pm10"]:

                supported_sensors.append({
                    "sensor_id": sensor.get("id"),
                    "pollutant": parameter.get("displayName"),
                    "parameter": pollutant,
                    "unit": parameter.get("units")
                })

        if supported_sensors:

            coordinates = location.get("coordinates") or {}
            owner = location.get("owner") or {}
            provider = location.get("provider") or {}

            candidates.append({
                "id": location.get("id"),
                "name": location.get("name"),
                "locality": location.get("locality"),
                "latitude": coordinates.get("latitude"),
                "longitude": coordinates.get("longitude"),
                "owner": owner.get("name"),
                "provider": provider.get("name"),
                "is_monitor": location.get("isMonitor"),
                "is_mobile": location.get("isMobile"),
                "sensors": supported_sensors
            })

    # Display results.
    print("\n======================================")
    print("       MUMBAI OPENAQ STATIONS")
    print("======================================")

    print("Total locations discovered:", len(all_locations))
    print("Locations with PM2.5/PM10 sensors:", len(candidates))

    for location in candidates:

        print("\n--------------------------------------")
        print("Location ID:", location["id"])
        print("Name:", location["name"])
        print("Locality:", location["locality"])
        print(
            "Coordinates:",
            location["latitude"],
            location["longitude"]
        )
        print("Owner:", location["owner"])
        print("Provider:", location["provider"])
        print("Reference monitor:", location["is_monitor"])
        print("Mobile location:", location["is_mobile"])

        print("Available sensors:")

        for sensor in location["sensors"]:

            print(
                "  Sensor ID:", sensor["sensor_id"],
                "| Pollutant:", sensor["pollutant"],
                "| Unit:", sensor["unit"]
            )

    print("\n======================================")
    print("       DISCOVERY COMPLETED")
    print("======================================")


if __name__ == "__main__":
    discover_stations()