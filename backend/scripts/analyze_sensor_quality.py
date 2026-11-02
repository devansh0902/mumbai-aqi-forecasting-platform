
import os
import pandas as pd


INPUT_FILE = os.path.join(
    "data",
    "mumbai_sensor_coverage.csv"
)

OUTPUT_FILE = os.path.join(
    "data",
    "mumbai_sensor_quality_report.csv"
)


def analyze_sensor_quality():

    print("\nLoading sensor inventory...")

    df = pd.read_csv(INPUT_FILE)

    # Keep sensors with actual returned data
    df = df[df["status"] == "DATA AVAILABLE"].copy()

    # Convert timestamp columns into datetime values
    df["first_record"] = pd.to_datetime(
        df["first_record"],
        utc=True,
        errors="coerce"
    )

    df["latest_record"] = pd.to_datetime(
        df["latest_record"],
        utc=True,
        errors="coerce"
    )

    # Group sensors by station
    results = []

    for location_id, group in df.groupby("location_id"):

        pollutants = set(group["pollutant"].str.upper())

        # We require both PM2.5 and PM10
        if not {"PM25", "PM10"}.issubset(pollutants):
            continue

        station_name = group["location_name"].iloc[0]

        # Select the sensor with the most records
        pm25 = group[
            group["pollutant"].str.upper() == "PM25"
        ].sort_values("records", ascending=False).iloc[0]

        pm10 = group[
            group["pollutant"].str.upper() == "PM10"
        ].sort_values("records", ascending=False).iloc[0]

        # Calculate each sensor's observed time span
        pm25_hours = (
            pm25["latest_record"] - pm25["first_record"]
        ).total_seconds() / 3600

        pm10_hours = (
            pm10["latest_record"] - pm10["first_record"]
        ).total_seconds() / 3600

        # Estimate missing hours within each sensor's time span
        pm25_expected = int(pm25_hours) + 1
        pm10_expected = int(pm10_hours) + 1

        pm25_missing = max(
            0,
            pm25_expected - int(pm25["records"])
        )

        pm10_missing = max(
            0,
            pm10_expected - int(pm10["records"])
        )

        # Calculate approximate completeness
        pm25_completeness = (
            int(pm25["records"]) / pm25_expected * 100
            if pm25_expected > 0 else 0
        )

        pm10_completeness = (
            int(pm10["records"]) / pm10_expected * 100
            if pm10_expected > 0 else 0
        )

        # Check whether the sensors have overlapping time ranges
        overlap_start = max(
            pm25["first_record"],
            pm10["first_record"]
        )

        overlap_end = min(
            pm25["latest_record"],
            pm10["latest_record"]
        )

        overlap_hours = max(
            0,
            (overlap_end - overlap_start).total_seconds() / 3600
        )

        results.append({

            "location_id": location_id,
            "station_name": station_name,

            "pm25_sensor_id": pm25["sensor_id"],
            "pm25_records": int(pm25["records"]),
            "pm25_missing_hours_est": pm25_missing,
            "pm25_completeness_est_pct": round(
                pm25_completeness, 2
            ),

            "pm10_sensor_id": pm10["sensor_id"],
            "pm10_records": int(pm10["records"]),
            "pm10_missing_hours_est": pm10_missing,
            "pm10_completeness_est_pct": round(
                pm10_completeness, 2
            ),

            "overlap_hours_est": round(overlap_hours, 2),

            "pm25_first_record": pm25["first_record"],
            "pm25_latest_record": pm25["latest_record"],
            "pm10_first_record": pm10["first_record"],
            "pm10_latest_record": pm10["latest_record"]

        })

    report = pd.DataFrame(results)

    if report.empty:
        print("No stations with both pollutants were found.")
        return

    report = report.sort_values(
        by=[
            "overlap_hours_est",
            "pm25_records",
            "pm10_records"
        ],
        ascending=False
    )

    os.makedirs("data", exist_ok=True)

    report.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    print("\n======================================")
    print(" SENSOR QUALITY ANALYSIS")
    print("======================================")

    print("Stations with both pollutants:", len(report))

    print("\nTop stations:")

    print(
        report[
            [
                "station_name",
                "pm25_records",
                "pm10_records",
                "pm25_completeness_est_pct",
                "pm10_completeness_est_pct",
                "overlap_hours_est"
            ]
        ].head(15).to_string(index=False)
    )

    print("\nQuality report created:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    analyze_sensor_quality()
