import os
import math
from datetime import datetime, timezone

import httpx
from dotenv import load_dotenv
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models import Station, AirQualityReading


# Load environment variables from backend/.env
load_dotenv()

OPENAQ_API_KEY = os.getenv("OPENAQ_API_KEY")

BASE_URL = "https://api.openaq.org/v3"
LOCATION_ID = 6927
SOURCE_NAME = "openaq"


def normalize_unit(unit: str):
    """
    Convert OpenAQ particulate matter units into our
    project's standard unit: µg/m³.
    """

    normalized = (
        unit.strip()
        .lower()
        .replace("μ", "µ")
        .replace(" ", "")
    )

    if normalized in ["µg/m³", "µg/m3", "ug/m3"]:
        return "µg/m³", 1.0

    if normalized in ["mg/m³", "mg/m3"]:
        return "µg/m³", 1000.0

    return None, None


def parse_utc_timestamp(timestamp: str):
    """
    Parse an ISO timestamp and return a timezone-aware UTC datetime.
    """

    if not timestamp:
        return None

    try:
        parsed = datetime.fromisoformat(
            timestamp.replace("Z", "+00:00")
        )

        # OpenAQ's utc field represents UTC.
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        return parsed.astimezone(timezone.utc)

    except (ValueError, TypeError):
        return None


def ingest_openaq_location(
    db: Session,
    location_id: int = LOCATION_ID
):
    """
    Fetch the latest PM2.5 and PM10 readings from OpenAQ
    and store new readings in PostgreSQL.
    """

    if not OPENAQ_API_KEY:
        raise RuntimeError(
            "OPENAQ_API_KEY is missing from backend/.env"
        )

    headers = {
        "X-API-Key": OPENAQ_API_KEY
    }

    summary = {
        "location_id": location_id,
        "retrieved": 0,
        "inserted": 0,
        "duplicates": 0,
        "rejected": 0
    }

    try:
        with httpx.Client(
            headers=headers,
            timeout=30
        ) as client:

            # 1. Fetch station information and sensor metadata.
            location_url = f"{BASE_URL}/locations/{location_id}"

            location_response = client.get(location_url)
            location_response.raise_for_status()

            location_results = location_response.json().get(
                "results", []
            )

            if not location_results:
                raise ValueError("OpenAQ returned no location data.")

            location = location_results[0]

            # 2. Identify the PM2.5 and PM10 sensors.
            sensor_details = {}

            for sensor in location.get("sensors", []):
                parameter = sensor.get("parameter", {}) or {}
                pollutant = parameter.get("name", "").lower()

                if pollutant in ["pm25", "pm2.5", "pm10"]:
                    sensor_details[sensor["id"]] = {
                        "pollutant": (
                            "PM2.5"
                            if pollutant in ["pm25", "pm2.5"]
                            else "PM10"
                        ),
                        "unit": parameter.get("units")
                    }

            if not sensor_details:
                raise ValueError(
                    "No PM2.5 or PM10 sensors found at this location."
                )

            # 3. Fetch the latest readings.
            latest_url = (
                f"{BASE_URL}/locations/{location_id}/latest"
            )

            latest_response = client.get(
                latest_url,
                params={"limit": 100}
            )
            latest_response.raise_for_status()

            latest_readings = latest_response.json().get(
                "results", []
            )

        # 4. Find or create the station in our database.
        coordinates = location.get("coordinates") or {}

        latitude = coordinates.get("latitude")
        longitude = coordinates.get("longitude")

        if latitude is None or longitude is None:
            raise ValueError(
                "OpenAQ location does not contain coordinates."
            )

        station = db.query(Station).filter(
            Station.source_name == SOURCE_NAME,
            Station.source_station_id == str(location_id)
        ).first()

        if station is None:
            station = Station(
                station_type="OpenAQ monitoring location",
                name=location.get("name") or f"OpenAQ location {location_id}",
                city="Mumbai",
                latitude=latitude,
                longitude=longitude,
                source_name=SOURCE_NAME,
                source_station_id=str(location_id)
            )

            db.add(station)
            db.flush()

        # 5. Process each latest reading.
        for item in latest_readings:

            sensor_id = item.get("sensorsId")

            # Ignore readings from pollutants other than PM2.5 and PM10.
            if sensor_id not in sensor_details:
                continue

            summary["retrieved"] += 1

            details = sensor_details[sensor_id]
            pollutant = details["pollutant"]
            source_unit = details["unit"]

            try:
                value = float(item.get("value"))

                if not math.isfinite(value) or value < 0:
                    summary["rejected"] += 1
                    continue

                canonical_unit, multiplier = normalize_unit(
                    source_unit
                )

                if canonical_unit is None:
                    summary["rejected"] += 1
                    continue

                value = value * multiplier

                timestamp_data = item.get("datetime") or {}
                recorded_at = parse_utc_timestamp(
                    timestamp_data.get("utc")
                )

                if recorded_at is None:
                    summary["rejected"] += 1
                    continue

            except (ValueError, TypeError):
                summary["rejected"] += 1
                continue

            # 6. Check whether this exact sensor reading already exists.
            existing_reading = db.query(
                AirQualityReading
            ).filter(
                AirQualityReading.station_id == station.id,
                AirQualityReading.source_name == SOURCE_NAME,
                AirQualityReading.source_sensor_id == str(sensor_id),
                AirQualityReading.recorded_at == recorded_at
            ).first()

            if existing_reading:
                summary["duplicates"] += 1
                continue

            # 7. Insert the new reading.
            new_reading = AirQualityReading(
                station_id=station.id,
                pollutant=pollutant,
                value=value,
                unit=canonical_unit,
                recorded_at=recorded_at,
                source_name=SOURCE_NAME,
                source_sensor_id=str(sensor_id)
            )

            # A savepoint lets us handle a duplicate safely if
            # another process inserts the same reading concurrently.
            try:
                with db.begin_nested():
                    db.add(new_reading)
                    db.flush()

                summary["inserted"] += 1

            except IntegrityError:
                summary["duplicates"] += 1

        # 8. Save the successful changes.
        db.commit()

        return summary

    except Exception:
        db.rollback()
        raise