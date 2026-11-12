import csv
from datetime import datetime, timedelta, timezone

import pytest

from scripts import evaluate_baselines


def _examples(origin_count=20):
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    rows = []
    for index in range(origin_count):
        origin = start + timedelta(hours=index * 24)
        for horizon in (24, 48, 72):
            target = origin + timedelta(hours=horizon)
            rows.append({
                "station_id": "2",
                "pollutant": "PM2.5",
                "origin": origin,
                "target_time": target,
                "horizon": horizon,
                "origin_value": float(index),
                "actual": float(index + horizon),
            })
    return rows, start


def test_seasonal_naive_uses_latest_value_available_at_origin():
    origin = datetime(2025, 1, 1, 12, tzinfo=timezone.utc)

    for horizon in (24, 48, 72):
        assert evaluate_baselines.seasonal_naive_source_time(
            origin,
            horizon,
        ) == origin


def test_chronological_split_purges_overlapping_targets():
    rows, start = _examples()

    train, test, splits = evaluate_baselines.chronological_holdout(rows)

    assert train
    assert test
    assert len(splits) == 1
    cutoff = splits[0]["cutoff"]
    test_start = splits[0]["test_start"]
    assert all(row["target_time"] < cutoff for row in train)
    assert all(row["origin"] >= test_start for row in test)
    assert test_start == cutoff + timedelta(hours=72)
    assert all(row["origin"] >= start for row in train + test)


def test_baseline_metrics_have_expected_values_and_equal_predictions():
    rows, start = _examples(origin_count=2)
    for row in rows:
        row["origin"] = start + timedelta(hours=72)
        row["target_time"] = row["origin"] + timedelta(hours=row["horizon"])
        row["origin_value"] = 10.0
        row["actual"] = 13.0

    metrics = evaluate_baselines.calculate_metrics(rows)

    assert len(metrics) == 6
    for result in metrics:
        assert result["samples"] == 2
        assert result["mae"] == pytest.approx(3.0)
        assert result["rmse"] == pytest.approx(3.0)
        assert result["bias"] == pytest.approx(-3.0)


def test_feature_loader_rejects_mismatched_target_horizon(tmp_path):
    path = tmp_path / "features.csv"
    fields = [
        "station_id",
        "target_pollutant",
        "forecast_origin_utc",
        "forecast_target_utc",
        "forecast_horizon_hours",
        "target_pollutant_value_at_origin",
        "target_value",
    ]
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerow({
            "station_id": "2",
            "target_pollutant": "PM2.5",
            "forecast_origin_utc": "2025-01-01T00:00:00Z",
            "forecast_target_utc": "2025-01-02T00:00:00Z",
            "forecast_horizon_hours": "48",
            "target_pollutant_value_at_origin": "10",
            "target_value": "11",
        })

    with pytest.raises(ValueError, match="does not match"):
        evaluate_baselines.load_feature_rows(path)


def test_feature_loader_rejects_duplicate_origin_horizon(tmp_path):
    path = tmp_path / "features.csv"
    fields = [
        "station_id",
        "target_pollutant",
        "forecast_origin_utc",
        "forecast_target_utc",
        "forecast_horizon_hours",
        "target_pollutant_value_at_origin",
        "target_value",
    ]
    row = {
        "station_id": "2",
        "target_pollutant": "PM2.5",
        "forecast_origin_utc": "2025-01-01T00:00:00Z",
        "forecast_target_utc": "2025-01-02T00:00:00Z",
        "forecast_horizon_hours": "24",
        "target_pollutant_value_at_origin": "10",
        "target_value": "11",
    }
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerow(row)
        writer.writerow(row)

    with pytest.raises(ValueError, match="duplicate station"):
        evaluate_baselines.load_feature_rows(path)
