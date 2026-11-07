
import pandas as pd

from scripts import analyze_hourly_quality


def test_detects_missing_hour_and_duplicate(tmp_path, monkeypatch):

    # Arrange: create a temporary CSV dataset
    data = {
        "station_id": [1001, 1001, 1001, 1001],
        "pollutant": ["PM2.5"] * 4,
        "recorded_at": [
            "2026-01-01T00:00:00Z",
            "2026-01-01T01:00:00Z",
            "2026-01-01T01:00:00Z",
            "2026-01-01T03:00:00Z",
        ],
        "value": [42, 45, 45, 49],
    }

    csv_file = tmp_path / "readings.csv"
    pd.DataFrame(data).to_csv(csv_file, index=False)

    monkeypatch.setattr(
        analyze_hourly_quality,
        "INPUT_FILE",
        csv_file
    )

    # Act: execute the analyzer
    report = analyze_hourly_quality.analyze_hourly_quality()

    # Assert: verify the calculations
    assert len(report) == 1

    result = report.iloc[0]

    assert result["total_records"] == 4
    assert result["duplicate_timestamps"] == 1
    assert result["expected_hours"] == 4
    assert result["observed_hours"] == 3
    assert result["missing_hours"] == 1
    assert result["completeness_pct"] == 75.0


def test_complete_data_has_100_percent_completeness(
    tmp_path, monkeypatch
):

    data = {
        "station_id": [1001, 1001, 1001],
        "pollutant": ["PM10"] * 3,
        "recorded_at": [
            "2026-01-01T00:00:00Z",
            "2026-01-01T01:00:00Z",
            "2026-01-01T02:00:00Z",
        ],
        "value": [75, 78, 80],
    }

    csv_file = tmp_path / "complete.csv"
    pd.DataFrame(data).to_csv(csv_file, index=False)

    monkeypatch.setattr(
        analyze_hourly_quality,
        "INPUT_FILE",
        csv_file
    )

    report = analyze_hourly_quality.analyze_hourly_quality()

    assert report.iloc[0]["missing_hours"] == 0
    assert report.iloc[0]["completeness_pct"] == 100.0
