
import os
import time
import httpx
import pandas as pd

from dotenv import load_dotenv


# Load environment variables from backend/.env
load_dotenv()

API_KEY = os.getenv("OPENAQ_API_KEY")

if not API_KEY:
    raise RuntimeError("OPENAQ_API_KEY is missing from .env")

BASE_URL = "https://api.openaq.org/v3"

INPUT_FILE = os.path.join(
    "data",
    "mumbai_sensor_quality_report.csv"
)

OUTPUT_FILE = os.path.join(
    "data",
    "mumbai_timestamp_audit.csv"
)

HEADERS = {
    "X-API-Key": API_KEY
}

PAGE_LIMIT = 1000



def fetch_sensor_timestamps(client, sensor_id, start, end):

    timestamps = []
    page = 1
    records_without_timestamp = 0

    while True:

        response = client.get(
            f"{BASE_URL}/sensors/{sensor_id}/hours",
            params={
                "datetime_from": start.isoformat(),
                "datetime_to": end.isoformat(),
                "limit": PAGE_LIMIT,
                "page": page
            }
        )

        response.raise_for_status()

        data = response.json()
        readings = data.get("results", [])

        if not readings:
            break

        for reading in readings:

            # OpenAQ stores hourly timestamps inside "period"
            period = reading.get("period") or {}

            datetime_info = (
                period.get("datetimeFrom") or {}
            )

            timestamp = datetime_info.get("utc")

            # Fallback in case the API returns a top-level field
            if not timestamp:
                datetime_info = (
                    reading.get("datetimeFrom") or {}
                )
                timestamp = datetime_info.get("utc")

            if timestamp:
                timestamps.append(
                    pd.to_datetime(timestamp, utc=True)
                )
            else:
                records_without_timestamp += 1

        print(
            f"    Sensor {sensor_id}: "
            f"page {page}, {len(readings)} records, "
            f"{len(timestamps)} timestamps extracted"
        )

        if len(readings) < PAGE_LIMIT:
            break

        page += 1

    print(
        f"    Records without timestamps: "
        f"{records_without_timestamp}"
    )

    return sorted(set(timestamps))



def calculate_completeness(timestamps):

    if not timestamps:
        return {
            "expected_hours": 0,
            "observed_hours": 0,
            "missing_hours": 0,
            "completeness_pct": 0
        }

    start = timestamps[0].floor("h")
    end = timestamps[-1].floor("h")

    expected = pd.date_range(
        start=start,
        end=end,
        freq="h"
    )

    observed = set(
        timestamp.floor("h")
        for timestamp in timestamps
    )

    missing = set(expected) - observed

    completeness = (
        len(observed) / len(expected) * 100
        if len(expected) else 0
    )

    return {
        "expected_hours": len(expected),
        "observed_hours": len(observed),
        "missing_hours": len(missing),
        "completeness_pct": round(completeness, 2)
    }


def audit_stations():

    print("\nLoading station quality report...")

    stations = pd.read_csv(INPUT_FILE)

    results = []

    with httpx.Client(
        headers=HEADERS,
        timeout=60
    ) as client:

        for _, station in stations.iterrows():

            location_name = station["station_name"]

            pm25_id = int(station["pm25_sensor_id"])
            pm10_id = int(station["pm10_sensor_id"])

            print("\n================================")
            print("Station:", location_name)
            print("PM2.5 sensor:", pm25_id)
            print("PM10 sensor:", pm10_id)
            print("================================")

            try:

                pm25_start = pd.to_datetime(
                    station["pm25_first_record"],
                    utc=True
                )

                pm25_end = pd.to_datetime(
                    station["pm25_latest_record"],
                    utc=True
                )

                pm10_start = pd.to_datetime(
                    station["pm10_first_record"],
                    utc=True
                )

                pm10_end = pd.to_datetime(
                    station["pm10_latest_record"],
                    utc=True
                )

                pm25_timestamps = fetch_sensor_timestamps(
                    client,
                    pm25_id,
                    pm25_start,
                    pm25_end
                )

                time.sleep(0.2)

                pm10_timestamps = fetch_sensor_timestamps(
                    client,
                    pm10_id,
                    pm10_start,
                    pm10_end
                )

                pm25_quality = calculate_completeness(
                    pm25_timestamps
                )

                pm10_quality = calculate_completeness(
                    pm10_timestamps
                )

                # Compare timestamps only within the shared period
                if pm25_timestamps and pm10_timestamps:

                    overlap_start = max(
                        min(pm25_timestamps),
                        min(pm10_timestamps)
                    ).floor("h")

                    overlap_end = min(
                        max(pm25_timestamps),
                        max(pm10_timestamps)
                    ).floor("h")

                    if overlap_start <= overlap_end:

                        expected_overlap = pd.date_range(
                            start=overlap_start,
                            end=overlap_end,
                            freq="h"
                        )

                        pm25_set = set(
                            t.floor("h") for t in pm25_timestamps
                        )

                        pm10_set = set(
                            t.floor("h") for t in pm10_timestamps
                        )

                        shared = (
                            pm25_set
                            & pm10_set
                            & set(expected_overlap)
                        )

                        shared_completeness = (
                            len(shared) / len(expected_overlap) * 100
                        )

                    else:
                        expected_overlap = []
                        shared = set()
                        shared_completeness = 0

                else:
                    expected_overlap = []
                    shared = set()
                    shared_completeness = 0

                results.append({

                    "station_name": location_name,
                    "location_id": station["location_id"],

                    "pm25_sensor_id": pm25_id,
                    "pm25_observed_hours": (
                        pm25_quality["observed_hours"]
                    ),
                    "pm25_missing_hours": (
                        pm25_quality["missing_hours"]
                    ),
                    "pm25_completeness_pct": (
                        pm25_quality["completeness_pct"]
                    ),

                    "pm10_sensor_id": pm10_id,
                    "pm10_observed_hours": (
                        pm10_quality["observed_hours"]
                    ),
                    "pm10_missing_hours": (
                        pm10_quality["missing_hours"]
                    ),
                    "pm10_completeness_pct": (
                        pm10_quality["completeness_pct"]
                    ),

                    "expected_overlap_hours": len(expected_overlap),
                    "matching_timestamps": len(shared),
                    "shared_completeness_pct": round(
                        shared_completeness, 2
                    ),

                    "status": "AUDIT COMPLETED"

                })

            except Exception as error:

                print("Audit failed:", error)

                results.append({
                    "station_name": location_name,
                    "location_id": station["location_id"],
                    "pm25_sensor_id": pm25_id,
                    "pm10_sensor_id": pm10_id,
                    "status": f"FAILED: {error}"
                })

    report = pd.DataFrame(results)

    report.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    print("\n================================")
    print("TIMESTAMP AUDIT COMPLETED")
    print("Stations processed:", len(report))
    print("Report:", OUTPUT_FILE)
    print("================================")


if __name__ == "__main__":
    audit_stations()
