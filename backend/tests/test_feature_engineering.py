import csv
from datetime import datetime, timedelta, timezone

import pytest

from scripts import engineer_features


def _hourly_observations(hours=220, missing=None):
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    missing = missing or set()
    observations = {}
    for pollutant, multiplier in (("PM2.5", 1.0), ("PM10", 2.0)):
        for index in range(hours):
            if index in missing:
                continue
            timestamp = start + timedelta(hours=index)
            observations[("2", pollutant, timestamp)] = {
                "value": index * multiplier,
                "measurement_count": 1,
            }
    return observations, start


def test_feature_rows_are_horizon_specific_and_use_past_only_features():
    observations, start = _hourly_observations()

    rows, skipped = engineer_features.build_feature_rows(observations)

    at_origin = [
        row for row in rows
        if row["target_pollutant"] == "PM2.5"
        and row["forecast_origin_utc"] == start.replace(hour=0).isoformat()
    ]
    assert at_origin == []

    origin_timestamp = (start + timedelta(hours=72)).isoformat()
    origin_rows = [
        row for row in rows
        if row["target_pollutant"] == "PM2.5"
        and row["forecast_origin_utc"] == origin_timestamp
    ]
    assert [row["forecast_horizon_hours"] for row in origin_rows] == [24, 48, 72]
    row_24h = next(
        row for row in origin_rows
        if row["forecast_horizon_hours"] == 24
    )
    assert row_24h["PM2.5_lag_1h"] == 71
    assert row_24h["PM2.5_lag_72h"] == 0
    assert row_24h["target_pollutant_value_at_origin"] == 72
    assert row_24h["PM2.5_rolling_72h_mean"] == pytest.approx(36.5)
    assert row_24h["PM10_lag_1h"] == 142
    assert row_24h["target_value"] == 96
    assert row_24h["forecast_target_utc"] == (
        start + timedelta(hours=96)
    ).isoformat()
    assert row_24h["forecast_horizon_hours"] == 24
    assert not any(
        key.startswith("target_") and key.endswith("h")
        for key in row_24h
    )
    assert skipped


def test_missing_observation_breaks_rolling_window_without_interpolation():
    observations, start = _hourly_observations(missing={50})

    rows, _ = engineer_features.build_feature_rows(observations)

    origins = {
        row["forecast_origin_utc"]
        for row in rows
        if row["target_pollutant"] == "PM2.5"
    }
    assert (start + timedelta(hours=122)).isoformat() not in origins
    assert (start + timedelta(hours=123)).isoformat() in origins


def test_missing_target_drops_only_its_forecast_horizon():
    observations, start = _hourly_observations(missing={96})

    rows, _ = engineer_features.build_feature_rows(observations)

    origin = (start + timedelta(hours=72)).isoformat()
    target_horizons = {
        row["forecast_horizon_hours"]
        for row in rows
        if row["target_pollutant"] == "PM2.5"
        and row["forecast_origin_utc"] == origin
    }
    assert target_horizons == {48, 72}


def test_hourly_loader_rejects_nonhourly_and_duplicate_buckets(tmp_path):
    path = tmp_path / "hourly.csv"
    fields = [
        "station_id",
        "pollutant",
        "recorded_at",
        "value",
        "measurement_count",
    ]
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        row = {
            "station_id": "2",
            "pollutant": "PM2.5",
            "recorded_at": "2025-01-01T00:00:00Z",
            "value": "12.5",
            "measurement_count": "1",
        }
        writer.writerow(row)
        writer.writerow(row)

    with pytest.raises(ValueError, match="Duplicate hourly"):
        engineer_features.load_hourly_dataset(path)

    row["recorded_at"] = "2025-01-01T00:30:00Z"
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerow(row)

    with pytest.raises(ValueError, match="not aligned to an hour"):
        engineer_features.load_hourly_dataset(path)
