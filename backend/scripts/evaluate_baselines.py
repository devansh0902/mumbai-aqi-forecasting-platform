import csv
import math
import statistics
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BACKEND_DIR / "data"
INPUT_FILE = DATA_DIR / "forecast_features.csv"
OUTPUT_FILE = DATA_DIR / "baseline_metrics.csv"
REPORT_FILE = BACKEND_DIR.parent / "docs" / "baseline_results.md"
HORIZONS = (24, 48, 72)
SEASONAL_PERIOD_HOURS = 24
TEST_FRACTION = 0.2
EMBARGO_HOURS = max(HORIZONS)


def load_feature_rows(path):
    required = {
        "station_id",
        "target_pollutant",
        "forecast_origin_utc",
        "forecast_target_utc",
        "forecast_horizon_hours",
        "target_pollutant_value_at_origin",
        "target_value",
    }
    rows = []
    seen = set()
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if not required.issubset(reader.fieldnames or []):
            missing = sorted(required - set(reader.fieldnames or []))
            raise ValueError(f"Feature dataset is missing columns: {missing}")

        for line_number, row in enumerate(reader, start=2):
            try:
                origin = datetime.fromisoformat(
                    row["forecast_origin_utc"].replace("Z", "+00:00")
                )
                target_time = datetime.fromisoformat(
                    row["forecast_target_utc"].replace("Z", "+00:00")
                )
                if (
                    origin.tzinfo is None
                    or origin.utcoffset() is None
                    or target_time.tzinfo is None
                    or target_time.utcoffset() is None
                ):
                    raise ValueError("timestamps must include timezone")
                origin = origin.astimezone(timezone.utc)
                target_time = target_time.astimezone(timezone.utc)
                horizon = int(row["forecast_horizon_hours"])
                origin_value = float(row["target_pollutant_value_at_origin"])
                actual = float(row["target_value"])
                if horizon not in HORIZONS:
                    raise ValueError(f"unsupported horizon: {horizon}")
                if target_time != origin + timedelta(hours=horizon):
                    raise ValueError("target timestamp does not match horizon")
                if (
                    not math.isfinite(origin_value)
                    or origin_value < 0
                    or not math.isfinite(actual)
                    or actual < 0
                ):
                    raise ValueError("baseline value or target is invalid")
                if not row["station_id"] or not row["target_pollutant"]:
                    raise ValueError("station and pollutant are required")
                key = (
                    row["station_id"],
                    row["target_pollutant"],
                    origin,
                    horizon,
                )
                if key in seen:
                    raise ValueError("duplicate station/pollutant/origin/horizon")
                seen.add(key)
            except (TypeError, ValueError, OverflowError) as error:
                raise ValueError(
                    f"Invalid feature row at line {line_number}: {error}"
                ) from error

            rows.append({
                "station_id": row["station_id"],
                "pollutant": row["target_pollutant"],
                "origin": origin,
                "target_time": target_time,
                "horizon": horizon,
                "origin_value": origin_value,
                "actual": actual,
            })

    if not rows:
        raise ValueError(f"No forecast feature rows found in {path}")
    return rows


def seasonal_naive_source_time(origin, horizon, period=SEASONAL_PERIOD_HOURS):
    """Return the latest same-season timestamp available at the origin."""

    if horizon <= 0 or period <= 0:
        raise ValueError("horizon and seasonal period must be positive.")
    cycles = (horizon - 1) // period + 1
    return origin + timedelta(hours=horizon - cycles * period)


def chronological_holdout(rows, test_fraction=TEST_FRACTION, embargo_hours=EMBARGO_HOURS):
    """Split each station/pollutant chronologically and purge overlapping labels."""

    if not 0 < test_fraction < 1:
        raise ValueError("test_fraction must be between 0 and 1.")
    if embargo_hours < 0:
        raise ValueError("embargo_hours cannot be negative.")

    grouped = defaultdict(list)
    for row in rows:
        grouped[(row["station_id"], row["pollutant"])].append(row)

    train_rows = []
    test_rows = []
    split_metadata = []
    for (station_id, pollutant), group in sorted(grouped.items()):
        origins = sorted({row["origin"] for row in group})
        if len(origins) < 2:
            raise ValueError(
                f"At least two unique origins required for {station_id}/{pollutant}."
            )
        split_index = max(1, min(
            len(origins) - 1,
            int(len(origins) * (1 - test_fraction)),
        ))
        cutoff = origins[split_index]
        test_start = cutoff + timedelta(hours=embargo_hours)

        group_train = [row for row in group if row["target_time"] < cutoff]
        group_test = [row for row in group if row["origin"] >= test_start]
        train_rows.extend(group_train)
        test_rows.extend(group_test)
        split_metadata.append({
            "station_id": station_id,
            "pollutant": pollutant,
            "unique_origins": len(origins),
            "cutoff": cutoff,
            "test_start": test_start,
            "train_rows": len(group_train),
            "test_rows": len(group_test),
        })

    if not train_rows or not test_rows:
        raise ValueError("Chronological split produced an empty train or test set.")
    return train_rows, test_rows, split_metadata


def calculate_metrics(rows):
    """Calculate baseline error metrics for each pollutant and lead time."""

    grouped = defaultdict(list)
    for row in rows:
        origin_value = row["origin_value"]
        season_time = seasonal_naive_source_time(
            row["origin"],
            row["horizon"],
        )
        if season_time != row["origin"]:
            raise ValueError(
                "This baseline runner requires a seasonal value observable "
                "at the forecast origin."
            )

        grouped[(row["station_id"], row["pollutant"], row["horizon"])].append(
            (row["actual"], origin_value, origin_value)
        )

    results = []
    for (station_id, pollutant, horizon), samples in sorted(grouped.items()):
        actuals = [sample[0] for sample in samples]
        for model_index, model_name in (
            (1, "persistence"),
            (2, "seasonal_naive_24h"),
        ):
            errors = [
                samples[index][model_index] - actuals[index]
                for index in range(len(samples))
            ]
            results.append({
                "station_id": station_id,
                "pollutant": pollutant,
                "horizon_hours": horizon,
                "model": model_name,
                "samples": len(samples),
                "mae": statistics.fmean(abs(error) for error in errors),
                "rmse": math.sqrt(
                    statistics.fmean(error * error for error in errors)
                ),
                "bias": statistics.fmean(errors),
            })
    return results


def write_metrics(path, rows):
    fields = [
        "station_id",
        "pollutant",
        "horizon_hours",
        "model",
        "samples",
        "mae",
        "rmse",
        "bias",
    ]
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({
                **row,
                "mae": f"{row['mae']:.6f}",
                "rmse": f"{row['rmse']:.6f}",
                "bias": f"{row['bias']:.6f}",
            })


def write_report(path, train_rows, test_rows, splits, metrics):
    lines = [
        "# Persistence and seasonal-naive baselines",
        "",
        "Evaluation uses generated forecast examples from the hourly dataset. "
        "For each station and pollutant, unique forecast origins are sorted "
        "chronologically; the earliest 80% define the training period. Training "
        "examples whose labels reach the cutoff are purged, and the test starts "
        f"{EMBARGO_HOURS} hours after it to prevent overlapping target windows.",
        "",
        "## Data and split",
        "",
        f"- Training examples after purging: {len(train_rows):,}.",
        f"- Held-out examples: {len(test_rows):,}.",
        "- Metrics are reported separately by pollutant and forecast horizon.",
        "- Metrics: MAE, RMSE, and signed bias (prediction minus actual), in µg/m³.",
        "- MAPE is omitted because it is inappropriate for zero/near-zero values.",
        "",
        "| Pollutant | Unique origins | Cutoff (UTC) | Test starts (UTC) | Train rows | Test rows |",
        "|---|---:|---|---|---:|---:|",
    ]
    for split in splits:
        lines.append(
            f"| {split['pollutant']} | {split['unique_origins']:,} | "
            f"{split['cutoff'].isoformat()} | {split['test_start'].isoformat()} | "
            f"{split['train_rows']:,} | {split['test_rows']:,} |"
        )

    lines.extend([
        "",
        "## Held-out results",
        "",
        "| Pollutant | Horizon (h) | Baseline | Samples | MAE | RMSE | Bias |",
        "|---|---:|---|---:|---:|---:|---:|",
    ])
    for row in metrics:
        lines.append(
            f"| {row['pollutant']} | {row['horizon_hours']} | "
            f"{row['model']} | {row['samples']:,} | {row['mae']:.3f} | "
            f"{row['rmse']:.3f} | {row['bias']:.3f} |"
        )

    lines.extend([
        "",
        "The 24-hour seasonal-naive forecast repeats the latest observed value "
        "from the same daily season that is available at forecast origin. For "
        "the evaluated 24-, 48-, and 72-hour horizons, this resolves to the "
        "origin value, so it is mathematically identical to persistence. Both "
        "are shown for clarity, not as independent benchmarks.",
        "",
        "## Limitations",
        "",
        "Each pollutant has its own chronological cutoff because valid origins "
        "differ. The resulting PM10 and PM2.5 test periods do not align and "
        "their scores should not be compared as if measured over the same dates.",
        "The held-out feature rows currently cover the legacy sensor era only; "
        "current sensor-era examples do not meet the feature builder's strict "
        "72-hour completeness requirement. These results therefore do not "
        "measure cross-sensor generalization, and the small, gappy dataset is "
        "not sufficient to claim a production-ready forecast. Metrics are "
        "benchmark references only; no model has been fitted.",
        "",
        "The feature CSV and metrics CSV are generated local artifacts and are "
        "not committed.",
        "",
    ])
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    rows = load_feature_rows(INPUT_FILE)
    train_rows, test_rows, splits = chronological_holdout(rows)
    metrics = calculate_metrics(test_rows)
    write_metrics(OUTPUT_FILE, metrics)
    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    write_report(REPORT_FILE, train_rows, test_rows, splits, metrics)

    print("Baseline evaluation completed.")
    print("Training rows after purge:", len(train_rows))
    print("Held-out rows:", len(test_rows))
    print("Metric groups:", len(metrics))
    print("Metrics:", OUTPUT_FILE)
    print("Report:", REPORT_FILE)
    for row in metrics:
        print(
            f"{row['pollutant']} {row['horizon_hours']}h "
            f"{row['model']}: n={row['samples']}, "
            f"MAE={row['mae']:.3f}, RMSE={row['rmse']:.3f}, "
            f"bias={row['bias']:.3f}"
        )


if __name__ == "__main__":
    main()
