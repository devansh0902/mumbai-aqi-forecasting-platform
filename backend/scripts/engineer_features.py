import csv
import math
import statistics
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BACKEND_DIR / "data"
INPUT_FILE = DATA_DIR / "clean_hourly_readings.csv"
OUTPUT_FILE = DATA_DIR / "forecast_features.csv"
TARGET_HORIZONS = (24, 48, 72)
LAGS = (1, 2, 3, 6, 12, 24, 48, 72)
ROLLING_WINDOWS = (3, 6, 12, 24, 48, 72)
POLLUTANTS = ("PM2.5", "PM10")


def load_hourly_dataset(path):
    """Load unique hourly observations and preserve absent buckets as gaps."""

    required = {
        "station_id",
        "pollutant",
        "recorded_at",
        "value",
        "measurement_count",
    }
    observations = {}
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if not required.issubset(reader.fieldnames or []):
            missing = sorted(required - set(reader.fieldnames or []))
            raise ValueError(f"Hourly dataset is missing columns: {missing}")

        for line_number, row in enumerate(reader, start=2):
            try:
                timestamp = datetime.fromisoformat(
                    row["recorded_at"].replace("Z", "+00:00")
                )
                if timestamp.tzinfo is None or timestamp.utcoffset() is None:
                    raise ValueError("timestamp has no timezone")
                timestamp = timestamp.astimezone(timezone.utc)
                if timestamp.minute or timestamp.second or timestamp.microsecond:
                    raise ValueError("timestamp is not aligned to an hour")

                station_id = row["station_id"]
                pollutant = row["pollutant"]
                value = float(row["value"])
                count = int(row["measurement_count"])
                if not station_id or pollutant not in POLLUTANTS:
                    raise ValueError("unknown station or pollutant")
                if not math.isfinite(value) or value < 0 or count < 1:
                    raise ValueError("invalid value or measurement count")
            except (KeyError, TypeError, ValueError, OverflowError) as error:
                raise ValueError(
                    f"Invalid hourly row at line {line_number}: {error}"
                ) from error

            key = (station_id, pollutant, timestamp)
            if key in observations:
                raise ValueError(
                    f"Duplicate hourly observation at line {line_number}: {key}"
                )
            observations[key] = {"value": value, "measurement_count": count}

    if not observations:
        raise ValueError(f"No hourly observations found in {path}")
    return observations


def _calendar_features(timestamp, prefix):
    hour = timestamp.hour
    day_of_year = timestamp.timetuple().tm_yday
    return {
        f"{prefix}_hour_utc": hour,
        f"{prefix}_day_of_week_utc": timestamp.weekday(),
        f"{prefix}_month_utc": timestamp.month,
        f"{prefix}_day_of_year_utc": day_of_year,
        f"{prefix}_hour_sin": math.sin(2 * math.pi * hour / 24),
        f"{prefix}_hour_cos": math.cos(2 * math.pi * hour / 24),
        f"{prefix}_day_of_week_sin": math.sin(2 * math.pi * timestamp.weekday() / 7),
        f"{prefix}_day_of_week_cos": math.cos(2 * math.pi * timestamp.weekday() / 7),
        f"{prefix}_day_of_year_sin": math.sin(2 * math.pi * day_of_year / 365.25),
        f"{prefix}_day_of_year_cos": math.cos(2 * math.pi * day_of_year / 365.25),
    }


def _rolling_features(values, origin, pollutant):
    features = {}
    for window in ROLLING_WINDOWS:
        prefix = f"{pollutant}_rolling_{window}h"
        start = origin - timedelta(hours=window - 1)
        window_values = [
            values.get(start + timedelta(hours=offset))
            for offset in range(window)
        ]
        if any(value is None for value in window_values):
            features[f"{prefix}_mean"] = None
            features[f"{prefix}_std"] = None
        else:
            features[f"{prefix}_mean"] = statistics.fmean(window_values)
            features[f"{prefix}_std"] = (
                statistics.pstdev(window_values) if window > 1 else 0.0
            )
    return features


def build_feature_rows(observations):
    """Build one row per valid origin and horizon, without crossing gaps."""

    groups = defaultdict(dict)
    for (station_id, pollutant, timestamp), observation in observations.items():
        groups[(station_id, pollutant)][timestamp] = observation["value"]

    rows = []
    skipped = defaultdict(int)
    for (station_id, target_pollutant), source_values in sorted(groups.items()):
        first_hour = min(source_values)
        last_hour = max(source_values)
        expected_hours = int((last_hour - first_hour).total_seconds() // 3600) + 1
        for origin_index in range(expected_hours):
            origin = first_hour + timedelta(hours=origin_index)
            own_lags = {
                lag: source_values.get(origin - timedelta(hours=lag))
                for lag in LAGS
            }
            if any(value is None for value in own_lags.values()):
                skipped[(station_id, target_pollutant, "lag")] += 1
                continue

            own_rolling = _rolling_features(
                source_values,
                origin,
                target_pollutant,
            )
            if any(
                own_rolling[
                    f"{target_pollutant}_rolling_{window}h_mean"
                ] is None
                for window in ROLLING_WINDOWS
            ):
                skipped[(station_id, target_pollutant, "rolling")] += 1
                continue

            base_features = {
                "station_id": station_id,
                "target_pollutant": target_pollutant,
                "forecast_origin_utc": origin.isoformat(),
                "target_pollutant_value_at_origin": source_values[origin],
                **_calendar_features(origin, "origin"),
            }
            for feature_pollutant in POLLUTANTS:
                source_group = groups.get((station_id, feature_pollutant), {})
                for lag in LAGS:
                    base_features[
                        f"{feature_pollutant}_lag_{lag}h"
                    ] = own_lags[lag] if feature_pollutant == target_pollutant else (
                        source_group.get(origin - timedelta(hours=lag))
                    )
                if feature_pollutant == target_pollutant:
                    base_features.update(own_rolling)
                else:
                    for window in ROLLING_WINDOWS:
                        prefix = f"{feature_pollutant}_rolling_{window}h"
                        start_time = origin - timedelta(hours=window - 1)
                        window_values = [
                            source_group.get(start_time + timedelta(hours=offset))
                            for offset in range(window)
                        ]
                        if any(value is None for value in window_values):
                            base_features[f"{prefix}_mean"] = None
                            base_features[f"{prefix}_std"] = None
                        else:
                            base_features[f"{prefix}_mean"] = statistics.fmean(
                                window_values
                            )
                            base_features[f"{prefix}_std"] = (
                                statistics.pstdev(window_values)
                                if window > 1 else 0.0
                            )

            for horizon in TARGET_HORIZONS:
                target_timestamp = origin + timedelta(hours=horizon)
                target = source_values.get(target_timestamp)
                if target is None:
                    skipped[(station_id, target_pollutant, "target")] += 1
                    continue
                rows.append({
                    **base_features,
                    "forecast_horizon_hours": horizon,
                    "forecast_target_utc": target_timestamp.isoformat(),
                    **_calendar_features(target_timestamp, "target"),
                    "target_value": target,
                })

    return rows, dict(skipped)


def write_feature_dataset(path, rows):
    if not rows:
        raise ValueError("No complete feature rows are available to export.")

    fields = list(rows[0])
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({
                key: (
                    f"{value:.8f}" if isinstance(value, float) else value
                )
                for key, value in row.items()
            })


def main():
    observations = load_hourly_dataset(INPUT_FILE)
    rows, skipped = build_feature_rows(observations)
    write_feature_dataset(OUTPUT_FILE, rows)

    counts = defaultdict(int)
    missing_features = defaultdict(int)
    for row in rows:
        counts[row["target_pollutant"]] += 1
        missing_features[row["target_pollutant"]] += sum(
            row[name] is None
            for name in row
            if name.startswith((
                "PM2.5_lag_",
                "PM10_lag_",
                "PM2.5_rolling_",
                "PM10_rolling_",
            ))
        )

    print("Feature engineering completed.")
    print("Hourly observations:", len(observations))
    print("Complete forecast feature rows:", len(rows))
    print("Rows by target:", dict(sorted(counts.items())))
    print(
        "Unavailable pollutant lag/rolling feature cells by target:",
        dict(sorted(missing_features.items())),
    )
    print("Skipped candidates by reason:", dict(sorted(skipped.items())))
    print("Output:", OUTPUT_FILE)
    print(
        "Note: rolling/lag features are observed-only; incomplete windows "
        "are not imputed."
    )


if __name__ == "__main__":
    main()
