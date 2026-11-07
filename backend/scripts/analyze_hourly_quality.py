
from pathlib import Path

import pandas as pd

# Paths relative to this script
DATA_DIR = Path(__file__).resolve().parents[1] / "data"
INPUT_FILE = DATA_DIR / "sample_hourly_readings.csv"


def analyze_hourly_quality():
    df = pd.read_csv(INPUT_FILE)

    # Convert timestamps to UTC
    df["recorded_at"] = pd.to_datetime(
        df["recorded_at"], utc=True, errors="coerce"
    )

    # Remove invalid timestamps
    df = df.dropna(subset=["recorded_at"])

    results = []

    for (station_id, pollutant), group in df.groupby(
        ["station_id", "pollutant"]
    ):
        group = group.sort_values("recorded_at")

        # Count repeated timestamps
        duplicates = group["recorded_at"].duplicated().sum()

        # Count distinct hours containing observations
        observed_hours = group["recorded_at"].dt.floor("h").nunique()

        first_hour = group["recorded_at"].min().floor("h")
        last_hour = group["recorded_at"].max().floor("h")

        expected_hours = len(
            pd.date_range(first_hour, last_hour, freq="h")
        )

        missing_hours = expected_hours - observed_hours

        completeness = (
            observed_hours / expected_hours * 100
            if expected_hours else 0
        )

        results.append({
            "station_id": station_id,
            "pollutant": pollutant,
            "total_records": len(group),
            "duplicate_timestamps": int(duplicates),
            "expected_hours": expected_hours,
            "observed_hours": observed_hours,
            "missing_hours": missing_hours,
            "completeness_pct": round(completeness, 2),
        })

    report = pd.DataFrame(results)

    print("\nHOURLY DATA QUALITY REPORT")
    print(report.to_string(index=False))

    return report


if __name__ == "__main__":
    analyze_hourly_quality()
