import csv
from datetime import datetime, timezone

import pytest

from scripts import exploratory_analysis


def _write_rows(path, rows):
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
        writer.writerows(rows)


def test_load_and_analyze_hourly_observations(tmp_path):
    source = tmp_path / "hourly.csv"
    _write_rows(source, [
        {
            "station_id": "2",
            "pollutant": "PM2.5",
            "recorded_at": "2025-01-01T00:00:00Z",
            "value": "10",
            "measurement_count": "2",
        },
        {
            "station_id": "2",
            "pollutant": "PM10",
            "recorded_at": "2025-01-01T00:00:00Z",
            "value": "20",
            "measurement_count": "2",
        },
        {
            "station_id": "2",
            "pollutant": "PM2.5",
            "recorded_at": "2025-01-01T03:00:00+01:00",
            "value": "30",
            "measurement_count": "1",
        },
        {
            "station_id": "2",
            "pollutant": "PM2.5",
            "recorded_at": "not-a-timestamp",
            "value": "50",
            "measurement_count": "1",
        },
    ])

    records, quality = exploratory_analysis.load_hourly_data(source)
    summaries, daily, profiles, weekdays, monthly, metadata = (
        exploratory_analysis.analyze_records(records)
    )

    pm25 = next(row for row in summaries if row["pollutant"] == "PM2.5")
    assert len(records) == 3
    assert quality == {"rejected_rows": 1, "duplicate_buckets": 0}
    assert pm25["hourly_observations"] == 2
    assert pm25["measurement_count"] == 3
    assert pm25["missing_hours"] == 1
    assert pm25["completeness_pct"] == pytest.approx(2 / 3 * 100)
    assert pm25["mean"] == pytest.approx(20)
    assert len(daily) == 2
    assert len(profiles) == 3
    assert len(weekdays) == 2
    assert monthly[0]["observed_days"] == 1
    assert metadata["paired_hours"] == 1
    assert metadata["pm25_pm10_pearson_correlation"] is None


def test_load_skips_duplicate_buckets_and_rejects_naive_timestamps(tmp_path):
    source = tmp_path / "hourly.csv"
    valid = {
        "station_id": "2",
        "pollutant": "PM10",
        "recorded_at": "2025-01-01T00:00:00Z",
        "value": "10",
        "measurement_count": "1",
    }
    _write_rows(source, [
        valid,
        valid,
        {
            **valid,
            "recorded_at": "2025-01-01T01:00:00",
        },
        {
            **valid,
            "recorded_at": "2025-01-01T02:00:00Z",
            "value": "-1",
        },
    ])

    records, quality = exploratory_analysis.load_hourly_data(source)

    assert len(records) == 1
    assert quality == {"rejected_rows": 2, "duplicate_buckets": 1}


def test_loader_reports_missing_required_columns(tmp_path):
    source = tmp_path / "incomplete.csv"
    source.write_text("station_id,pollutant\n", encoding="utf-8")

    with pytest.raises(ValueError, match="missing columns"):
        exploratory_analysis.load_hourly_data(source)


def test_analyze_records_reports_paired_correlation_and_weekday():
    records = []
    for hour, pm25, pm10 in (
        (0, 1.0, 2.0),
        (1, 2.0, 4.0),
        (2, 3.0, 6.0),
    ):
        recorded_at = datetime(2025, 1, 6, hour, tzinfo=timezone.utc)
        for pollutant, value in (("PM2.5", pm25), ("PM10", pm10)):
            records.append({
                "station_id": "2",
                "pollutant": pollutant,
                "recorded_at": recorded_at,
                "value": value,
                "measurement_count": 1,
            })

    _, _, _, weekdays, _, metadata = exploratory_analysis.analyze_records(
        records
    )

    assert metadata["paired_hours"] == 3
    assert metadata["pm25_pm10_pearson_correlation"] == pytest.approx(1.0)
    assert all(row["weekday"] == 0 for row in weekdays)


def test_distribution_chart_discloses_p99_overflow(tmp_path):
    output = tmp_path / "distribution.svg"
    records = [
        {"pollutant": "PM2.5", "value": float(value)}
        for value in range(1, 101)
    ]

    exploratory_analysis.write_distribution_chart(output, records)

    svg = output.read_text(encoding="utf-8")
    assert "p99=" in svg
    assert "&gt;p99=" in svg
    assert "<rect " in svg
