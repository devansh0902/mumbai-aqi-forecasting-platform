
from datetime import datetime
import math

import httpx
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models import Station, AirQualityReading
from app.services.ingestion import (
    OPENAQ_API_KEY,
    BASE_URL,
    LOCATION_ID,
    SOURCE_NAME,
    normalize_unit,
    parse_utc_timestamp,
)


# Sensors verified to have historical readings at Colaba.
ACTIVE_SENSOR_IDS = {
    "12235925",  # PM10
    "12235926",  # PM2.5
}


def backfill_openaq_location(
    db: Session,
    datetime_from: datetime,
    datetime_to: datetime,
    location_id: int = LOCATION_ID,
    page_limit: int = 1000,
):
    """
    Download historical PM2.5 and PM10 measurements
    from OpenAQ and save them in PostgreSQL.

    Only the verified active Colaba sensors are processed.
    """

    if not OPENAQ_API_KEY:
        raise RuntimeError("OPENAQ_API_KEY is missing")

    # Validate the requested date range.
    if (
        datetime_from.tzinfo is None
        or datetime_from.utcoffset() is None
        or datetime_to.tzinfo is None
        or datetime_to.utcoffset() is None
    ):
        raise ValueError("Both dates must include a timezone.")

    if datetime_from >= datetime_to:
        raise ValueError("Start date must be earlier than end date.")

    if not 1 <= page_limit <= 1000:
        raise ValueError("page_limit must be between 1 and 1000.")

    # Normalize requested dates to UTC.
    datetime_from = datetime_from.astimezone(datetime_from.tzinfo)
    datetime_to = datetime_to.astimezone(datetime_to.tzinfo)

    headers = {"X-API-Key": OPENAQ_API_KEY}

    summary = {
        "location_id": location_id,
        "sensors_checked": 0,
        "retrieved": 0,
        "inserted": 0,
        "duplicates": 0,
        "rejected": 0,
        "skipped_sensors": 0,
    }

    try:
        with httpx.Client(
            headers=headers,
            timeout=60,
        ) as client:

            # 1. Retrieve location metadata.
            location_url = f"{BASE_URL}/locations/{location_id}"

            response = client.get(location_url)
            response.raise_for_status()

            results = response.json().get("results", [])

            if not results:
                raise ValueError("OpenAQ returned no location.")

            location = results[0]
            coordinates = location.get("coordinates") or {}

            latitude = coordinates.get("latitude")
            longitude = coordinates.get("longitude")

            if latitude is None or longitude is None:
                raise ValueError("Location coordinates are missing.")

            # 2. Find or create the database station.
            station = (
                db.query(Station)
                .filter(
                    Station.source_name == SOURCE_NAME,
                    Station.source_station_id == str(location_id),
                )
                .first()
            )

            if station is None:
                station = Station(
                    station_type="OpenAQ monitoring location",
                    name=location.get("name") or f"OpenAQ {location_id}",
                    city="Mumbai",
                    latitude=latitude,
                    longitude=longitude,
                    source_name=SOURCE_NAME,
                    source_station_id=str(location_id),
                )

                db.add(station)
                db.flush()

            # 3. Process only the selected sensors.
            for sensor in location.get("sensors", []):

                sensor_id = str(sensor.get("id"))

                if sensor_id not in ACTIVE_SENSOR_IDS:
                    summary["skipped_sensors"] += 1
                    continue

                parameter = sensor.get("parameter") or {}
                pollutant_name = (
                    parameter.get("name") or ""
                ).lower()

                if pollutant_name not in ["pm25", "pm2.5", "pm10"]:
                    continue

                pollutant = (
                    "PM2.5"
                    if pollutant_name in ["pm25", "pm2.5"]
                    else "PM10"
                )

                source_unit = parameter.get("units") or ""

                canonical_unit, multiplier = normalize_unit(
                    source_unit
                )

                if canonical_unit is None:
                    print(
                        f"Skipping sensor {sensor_id}: "
                        f"unsupported unit {source_unit}"
                    )
                    summary["skipped_sensors"] += 1
                    continue

                summary["sensors_checked"] += 1

                page = 1

                # 4. Fetch all available pages.
                while True:

                    history_url = (
                        f"{BASE_URL}/sensors/{sensor_id}/measurements"
                    )

                    params = {
                        "datetime_from": datetime_from.isoformat(),
                        "datetime_to": datetime_to.isoformat(),
                        "limit": page_limit,
                        "page": page,
                    }

                    history_response = client.get(
                        history_url,
                        params=params,
                    )

                    history_response.raise_for_status()

                    data = history_response.json()
                    readings = data.get("results", [])

                    if not readings:
                        break

                    # 5. Validate and store each measurement.
                    for item in readings:

                        summary["retrieved"] += 1

                        try:
                            value = float(item.get("value"))

                            if not math.isfinite(value) or value < 0:
                                summary["rejected"] += 1
                                continue

                            value *= multiplier

                            period = item.get("period") or {}
                            datetime_data = (
                                period.get("datetimeFrom") or {}
                            )

                            recorded_at = parse_utc_timestamp(
                                datetime_data.get("utc")
                            )

                            if recorded_at is None:
                                summary["rejected"] += 1
                                continue

                            # Reject measurements outside our requested window.
                            if not (
                                datetime_from <= recorded_at < datetime_to
                            ):
                                summary["rejected"] += 1
                                continue

                        except (TypeError, ValueError, OverflowError):
                            summary["rejected"] += 1
                            continue

                        # 6. Check for an existing measurement.
                        existing = (
                            db.query(AirQualityReading)
                            .filter(
                                AirQualityReading.station_id == station.id,
                                AirQualityReading.source_name == SOURCE_NAME,
                                AirQualityReading.source_sensor_id == sensor_id,
                                AirQualityReading.recorded_at == recorded_at,
                            )
                            .first()
                        )

                        if existing:
                            summary["duplicates"] += 1
                            continue

                        new_reading = AirQualityReading(
                            station_id=station.id,
                            pollutant=pollutant,
                            value=value,
                            unit=canonical_unit,
                            recorded_at=recorded_at,
                            source_name=SOURCE_NAME,
                            source_sensor_id=sensor_id,
                        )

                        # Savepoint protects the surrounding transaction.
                        try:
                            with db.begin_nested():
                                db.add(new_reading)
                                db.flush()

                            summary["inserted"] += 1

                        except IntegrityError:
                            summary["duplicates"] += 1

                    print(
                        f"Sensor {sensor_id}: "
                        f"completed page {page}, "
                        f"{len(readings)} records received."
                    )

                    # Stop when the API returns a short page.
                    if len(readings) < page_limit:
                        break

                    page += 1

        # 7. Commit successfully processed measurements.
        db.commit()

        return summary

    except Exception:
        db.rollback()
        raise
