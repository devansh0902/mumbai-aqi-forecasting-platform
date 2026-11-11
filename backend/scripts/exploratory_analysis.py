import csv
import math
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent
DATA_FILE = BACKEND_DIR / "data" / "clean_hourly_readings.csv"
SUMMARY_FILE = BACKEND_DIR / "data" / "eda_summary.csv"
DAILY_FILE = BACKEND_DIR / "data" / "eda_daily_means.csv"
REPORT_FILE = PROJECT_DIR / "docs" / "eda_report.md"
DAILY_PLOT_FILE = PROJECT_DIR / "docs" / "eda_daily_trends.svg"
HOURLY_PLOT_FILE = PROJECT_DIR / "docs" / "eda_hourly_profile.svg"
WEEKLY_PLOT_FILE = PROJECT_DIR / "docs" / "eda_weekly_profile.svg"
DISTRIBUTION_PLOT_FILE = PROJECT_DIR / "docs" / "eda_distributions.svg"


def load_hourly_data(path):
    """Load unique, valid UTC hourly observations and count rejected rows."""

    required = {
        "station_id",
        "pollutant",
        "recorded_at",
        "value",
        "measurement_count",
    }
    records = []
    rejected_rows = 0
    duplicate_buckets = 0
    seen_buckets = set()

    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if not required.issubset(reader.fieldnames or []):
            missing = sorted(required - set(reader.fieldnames or []))
            raise ValueError(f"Hourly dataset is missing columns: {missing}")

        for row in reader:
            try:
                recorded_at = datetime.fromisoformat(
                    row["recorded_at"].replace("Z", "+00:00")
                )
                if recorded_at.tzinfo is None or recorded_at.utcoffset() is None:
                    raise ValueError("recorded_at must include a timezone")
                recorded_at = recorded_at.astimezone(timezone.utc)

                value = float(row["value"])
                measurement_count = int(row["measurement_count"])
                station_id = row["station_id"]
                pollutant = row["pollutant"]
                if (
                    not station_id
                    or not pollutant
                    or not math.isfinite(value)
                    or value < 0
                    or measurement_count < 1
                ):
                    raise ValueError("invalid hourly observation")
            except (KeyError, TypeError, ValueError, OverflowError):
                rejected_rows += 1
                continue

            key = (station_id, pollutant, recorded_at)
            if key in seen_buckets:
                duplicate_buckets += 1
                continue
            seen_buckets.add(key)
            records.append({
                "station_id": station_id,
                "pollutant": pollutant,
                "recorded_at": recorded_at,
                "value": value,
                "measurement_count": measurement_count,
            })

    records.sort(
        key=lambda item: (
            item["station_id"],
            item["pollutant"],
            item["recorded_at"],
        )
    )
    return records, {
        "rejected_rows": rejected_rows,
        "duplicate_buckets": duplicate_buckets,
    }


def percentile(sorted_values, fraction):
    """Return a linearly interpolated percentile from an ascending sequence."""

    if not sorted_values:
        return 0.0
    position = (len(sorted_values) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    weight = position - lower
    return sorted_values[lower] * (1 - weight) + sorted_values[upper] * weight


def analyze_records(records):
    """Summarize distributions, temporal patterns and paired-pollutant data."""

    groups = defaultdict(list)
    for record in records:
        groups[(record["station_id"], record["pollutant"])].append(record)

    summaries = []
    daily_means = []
    hourly_values = defaultdict(list)
    weekday_values = defaultdict(list)
    monthly_values = defaultdict(list)
    monthly_days = defaultdict(set)
    paired_values = defaultdict(dict)

    for (station_id, pollutant), group in sorted(groups.items()):
        group.sort(key=lambda item: item["recorded_at"])
        values = sorted(item["value"] for item in group)
        first = group[0]["recorded_at"]
        last = group[-1]["recorded_at"]
        expected_hours = int((last - first).total_seconds() // 3600) + 1
        q1 = percentile(values, 0.25)
        median = percentile(values, 0.5)
        q3 = percentile(values, 0.75)
        iqr = q3 - q1
        daily = defaultdict(list)

        for record in group:
            day = record["recorded_at"].date()
            daily[day].append(record["value"])
            weekday_values[
                (station_id, pollutant, day.weekday())
            ].append(record["value"])
            monthly_values[
                (station_id, pollutant, day.strftime("%Y-%m"))
            ].append(record["value"])
            monthly_days[
                (station_id, pollutant, day.strftime("%Y-%m"))
            ].add(day)
            hourly_values[(station_id, pollutant, record["recorded_at"].hour)].append(
                record["value"]
            )
            paired_values[(station_id, record["recorded_at"])][pollutant] = (
                record["value"]
            )

        for day, day_values in sorted(daily.items()):
            daily_means.append({
                "station_id": station_id,
                "pollutant": pollutant,
                "date": day.isoformat(),
                "hourly_observations": len(day_values),
                "mean": statistics.fmean(day_values),
            })

        summaries.append({
            "station_id": station_id,
            "pollutant": pollutant,
            "hourly_observations": len(group),
            "first_hour_utc": first.isoformat(),
            "last_hour_utc": last.isoformat(),
            "expected_hours": expected_hours,
            "missing_hours": expected_hours - len(group),
            "completeness_pct": 100 * len(group) / expected_hours,
            "measurement_count": sum(
                item["measurement_count"] for item in group
            ),
            "mean": statistics.fmean(values),
            "median": median,
            "q1": q1,
            "q3": q3,
            "minimum": values[0],
            "maximum": values[-1],
            "zero_observations": sum(value == 0 for value in values),
            "iqr_outliers": sum(
                value < q1 - 1.5 * iqr or value > q3 + 1.5 * iqr
                for value in values
            ),
        })

    profiles = []
    for (station_id, pollutant, hour), values in sorted(hourly_values.items()):
        profiles.append({
            "station_id": station_id,
            "pollutant": pollutant,
            "utc_hour": hour,
            "mean": statistics.fmean(values),
            "observations": len(values),
        })

    weekday_profiles = []
    for (station_id, pollutant, weekday), values in sorted(
        weekday_values.items()
    ):
        weekday_profiles.append({
            "station_id": station_id,
            "pollutant": pollutant,
            "weekday": weekday,
            "mean": statistics.fmean(values),
            "observations": len(values),
        })

    monthly_means = []
    for (station_id, pollutant, year_month), values in sorted(
        monthly_values.items()
    ):
        monthly_means.append({
            "station_id": station_id,
            "pollutant": pollutant,
            "year_month": year_month,
            "observed_days": len(
                monthly_days[(station_id, pollutant, year_month)]
            ),
            "hourly_observations": len(values),
            "mean": statistics.fmean(values),
        })

    paired = [
        item for item in paired_values.values()
        if "PM2.5" in item and "PM10" in item
    ]
    correlation = None
    if len(paired) >= 2:
        pm25 = [item["PM2.5"] for item in paired]
        pm10 = [item["PM10"] for item in paired]
        if statistics.pstdev(pm25) and statistics.pstdev(pm10):
            correlation = statistics.correlation(pm25, pm10)

    return summaries, daily_means, profiles, weekday_profiles, monthly_means, {
        "paired_hours": len(paired),
        "pm25_pm10_pearson_correlation": correlation,
    }


def write_csv(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({
                key: (
                    f"{value:.6f}"
                    if isinstance(value, float)
                    else value
                )
                for key, value in row.items()
            })


def _svg_text(x, y, text, size=12, anchor="start"):
    escaped = (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" '
        f'text-anchor="{anchor}">{escaped}</text>'
    )


def write_line_chart(path, title, series, width=1000, height=440):
    """Write an SVG line chart, breaking lines across missing calendar days."""

    left, right, top, bottom = 72, width - 24, 58, height - 58
    all_points = [
        (day, value)
        for points in series.values()
        for day, value in points
    ]
    if not all_points:
        return

    first_day = min(day for day, _ in all_points)
    last_day = max(day for day, _ in all_points)
    day_span = max((last_day - first_day).days, 1)
    y_max = max(
        percentile(sorted(value for _, value in all_points), 0.99),
        1.0,
    )
    colors = {"PM2.5": "#1877b8", "PM10": "#e67e22"}
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}">',
        "<style>text{font-family:Arial,sans-serif;fill:#253247}"
        "line{stroke:#d9e0e8;stroke-width:1}</style>",
        _svg_text(width / 2, 28, title, 18, "middle"),
    ]

    for index in range(5):
        y_value = y_max * index / 4
        y = bottom - (bottom - top) * index / 4
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}"/>')
        parts.append(_svg_text(left - 8, y + 4, f"{y_value:.0f}", 10, "end"))

    parts.extend([
        _svg_text(left, height - 16, first_day.isoformat(), 10),
        _svg_text(right, height - 16, last_day.isoformat(), 10, "end"),
        _svg_text(
            18,
            (top + bottom) / 2,
            "µg/m³ (p99 cap)",
            10,
            "middle",
        ),
    ])

    for pollutant, points in series.items():
        points = sorted(points)
        segment = []
        prior_day = None
        for day, value in points:
            if prior_day is not None and (day - prior_day).days > 1:
                if len(segment) > 1:
                    parts.append(
                        f'<polyline fill="none" stroke="{colors[pollutant]}" '
                        f'stroke-width="1.5" points="{" ".join(segment)}"/>'
                    )
                segment = []
            x = left + (right - left) * (day - first_day).days / day_span
            y = bottom - (bottom - top) * min(value, y_max) / y_max
            segment.append(f"{x:.1f},{y:.1f}")
            prior_day = day
        if len(segment) > 1:
            parts.append(
                f'<polyline fill="none" stroke="{colors[pollutant]}" '
                f'stroke-width="1.5" points="{" ".join(segment)}"/>'
            )
        for day, value in points:
            x = left + (right - left) * (day - first_day).days / day_span
            y = bottom - (bottom - top) * min(value, y_max) / y_max
            parts.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.5" '
                f'fill="{colors[pollutant]}"/>'
            )

    for index, pollutant in enumerate(series):
        x = right - 130 + index * 82
        parts.append(
            f'<line x1="{x}" y1="43" x2="{x + 18}" y2="43" '
            f'stroke="{colors[pollutant]}" stroke-width="3"/>'
        )
        parts.append(_svg_text(x + 24, 47, pollutant, 11))

    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


def write_distribution_chart(path, records, width=1000, height=520):
    """Write separate hourly-value histograms with a visible p99 overflow bin."""

    left, right = 78, width - 28
    panel_top, panel_height, bins = 58, 205, 20
    colors = {"PM2.5": "#1877b8", "PM10": "#e67e22"}
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}">',
        "<style>text{font-family:Arial,sans-serif;fill:#253247}"
        "line{stroke:#d9e0e8;stroke-width:1}</style>",
        _svg_text(width / 2, 28, "Hourly concentration distributions", 18, "middle"),
    ]

    for index, pollutant in enumerate(("PM2.5", "PM10")):
        values = sorted(
            row["value"] for row in records
            if row["pollutant"] == pollutant
        )
        if not values:
            continue
        ceiling = max(percentile(values, 0.99), 1.0)
        counts = [0] * bins
        overflow = 0
        for value in values:
            if value > ceiling:
                overflow += 1
            else:
                bin_index = min(int(value / ceiling * bins), bins - 1)
                counts[bin_index] += 1

        top = panel_top + index * 235
        bottom = top + panel_height - 34
        max_count = max(counts + [overflow, 1])
        parts.append(_svg_text(
            left,
            top - 8,
            f"{pollutant} (n={len(values):,}; p99={ceiling:.1f}; "
            f">p99={overflow:,})",
            12,
        ))
        parts.append(f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}"/>')
        bar_width = (right - left) / bins
        for bin_index, count in enumerate(counts):
            bar_height = (bottom - top) * count / max_count
            x = left + bin_index * bar_width
            y = bottom - bar_height
            parts.append(
                f'<rect x="{x + 1:.1f}" y="{y:.1f}" '
                f'width="{bar_width - 2:.1f}" height="{bar_height:.1f}" '
                f'fill="{colors[pollutant]}"/>'
            )
        parts.append(_svg_text(left, bottom + 18, "0", 10))
        parts.append(_svg_text(right, bottom + 18, f"{ceiling:.0f} µg/m³", 10, "end"))
        parts.append(_svg_text(left, bottom + 31, "Bins above p99 are reported separately.", 9))

    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


def write_hourly_profile(path, profiles, width=1000, height=440):
    """Write mean concentrations by UTC hour with per-hour sample counts."""

    left, right, top, bottom = 72, width - 24, 58, height - 58
    relevant = [row for row in profiles if row["pollutant"] in {"PM2.5", "PM10"}]
    if not relevant:
        return

    max_value = max(row["mean"] for row in relevant)
    y_max = max(max_value * 1.1, 1.0)
    colors = {"PM2.5": "#1877b8", "PM10": "#e67e22"}
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}">',
        "<style>text{font-family:Arial,sans-serif;fill:#253247}"
        "line{stroke:#d9e0e8;stroke-width:1}</style>",
        _svg_text(width / 2, 28, "Mean hourly concentration by UTC hour", 18, "middle"),
    ]

    for index in range(5):
        value = y_max * index / 4
        y = bottom - (bottom - top) * index / 4
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}"/>')
        parts.append(_svg_text(left - 8, y + 4, f"{value:.0f}", 10, "end"))

    for hour in range(24):
        x = left + (right - left) * hour / 23
        parts.append(_svg_text(x, height - 20, hour, 10, "middle"))

    for pollutant in ("PM2.5", "PM10"):
        hourly = {
            row["utc_hour"]: row["mean"]
            for row in relevant
            if row["pollutant"] == pollutant
        }
        coordinates = []
        for hour in range(24):
            if hour not in hourly:
                continue
            x = left + (right - left) * hour / 23
            y = bottom - (bottom - top) * hourly[hour] / y_max
            coordinates.append(f"{x:.1f},{y:.1f}")
        if coordinates:
            parts.append(
                f'<polyline fill="none" stroke="{colors[pollutant]}" '
                f'stroke-width="2" points="{" ".join(coordinates)}"/>'
            )

    for index, pollutant in enumerate(("PM2.5", "PM10")):
        x = right - 130 + index * 82
        parts.append(
            f'<line x1="{x}" y1="43" x2="{x + 18}" y2="43" '
            f'stroke="{colors[pollutant]}" stroke-width="3"/>'
        )
        parts.append(_svg_text(x + 24, 47, pollutant, 11))

    parts.extend([
        _svg_text(18, (top + bottom) / 2, "µg/m³", 11, "middle"),
        "</svg>",
    ])
    path.write_text("\n".join(parts), encoding="utf-8")


def write_weekday_profile(path, profiles, width=1000, height=440):
    """Write observed means by UTC weekday with a separate pollutant line."""

    left, right, top, bottom = 72, width - 24, 58, height - 58
    relevant = [
        row for row in profiles
        if row["pollutant"] in {"PM2.5", "PM10"}
    ]
    if not relevant:
        return

    max_value = max(row["mean"] for row in relevant)
    y_max = max(max_value * 1.1, 1.0)
    colors = {"PM2.5": "#1877b8", "PM10": "#e67e22"}
    weekdays = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}">',
        "<style>text{font-family:Arial,sans-serif;fill:#253247}"
        "line{stroke:#d9e0e8;stroke-width:1}</style>",
        _svg_text(width / 2, 28, "Mean concentration by UTC weekday", 18, "middle"),
    ]

    for index in range(5):
        value = y_max * index / 4
        y = bottom - (bottom - top) * index / 4
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}"/>')
        parts.append(_svg_text(left - 8, y + 4, f"{value:.0f}", 10, "end"))

    for weekday, label in enumerate(weekdays):
        x = left + (right - left) * weekday / 6
        parts.append(_svg_text(x, height - 20, label, 10, "middle"))

    for pollutant in ("PM2.5", "PM10"):
        by_weekday = {
            row["weekday"]: row["mean"]
            for row in relevant
            if row["pollutant"] == pollutant
        }
        coordinates = []
        for weekday in range(7):
            if weekday not in by_weekday:
                continue
            x = left + (right - left) * weekday / 6
            y = bottom - (bottom - top) * by_weekday[weekday] / y_max
            coordinates.append(f"{x:.1f},{y:.1f}")
        if coordinates:
            parts.append(
                f'<polyline fill="none" stroke="{colors[pollutant]}" '
                f'stroke-width="2" points="{" ".join(coordinates)}"/>'
            )

    for index, pollutant in enumerate(("PM2.5", "PM10")):
        x = right - 130 + index * 82
        parts.append(
            f'<line x1="{x}" y1="43" x2="{x + 18}" y2="43" '
            f'stroke="{colors[pollutant]}" stroke-width="3"/>'
        )
        parts.append(_svg_text(x + 24, 47, pollutant, 11))

    parts.extend([
        _svg_text(18, (top + bottom) / 2, "µg/m³", 11, "middle"),
        "</svg>",
    ])
    path.write_text("\n".join(parts), encoding="utf-8")


def write_report(
    path,
    summaries,
    metadata,
    source_quality,
    weekday_profiles,
    monthly_means,
):
    """Write the EDA findings and limits alongside chart links."""

    lines = [
        "# Exploratory data analysis",
        "",
        "Source: `backend/data/clean_hourly_readings.csv`, generated from "
        "database readings using UTC hourly averages. Daily means are "
        "calculated only from observed hourly values; missing hours are not "
        "interpolated.",
        "",
        "## Data profile",
        "",
        f"- Valid hourly rows: {sum(row['hourly_observations'] for row in summaries):,}",
        f"- Duplicate hourly buckets skipped: {source_quality['duplicate_buckets']:,}",
        f"- Invalid rows skipped: {source_quality['rejected_rows']:,}",
        f"- Paired PM2.5/PM10 hours: {metadata['paired_hours']:,}",
    ]
    correlation = metadata["pm25_pm10_pearson_correlation"]
    lines.append(
        "- Paired-hour Pearson correlation: "
        + ("not available" if correlation is None else f"{correlation:.3f}")
    )
    lines.extend(["", "## Pollutant summaries", ""])

    for row in summaries:
        lines.extend([
            f"### {row['pollutant']} (station {row['station_id']})",
            "",
            f"- Observations: {row['hourly_observations']:,}; span: "
            f"{row['first_hour_utc']} to {row['last_hour_utc']}.",
            f"- Hourly coverage over the inclusive observed span: "
            f"{row['completeness_pct']:.2f}% "
            f"({row['missing_hours']:,} of {row['expected_hours']:,} hours missing).",
            f"- Mean / median: {row['mean']:.2f} / {row['median']:.2f} µg/m³; "
            f"Q1–Q3: {row['q1']:.2f}–{row['q3']:.2f} µg/m³.",
            f"- Minimum / maximum: {row['minimum']:.2f} / "
            f"{row['maximum']:.2f} µg/m³; zero-valued hours: "
            f"{row['zero_observations']:,}.",
            f"- Tukey 1.5×IQR review flags: {row['iqr_outliers']:,}. "
            "These are candidates for inspection, not automatically invalid data.",
            "",
        ])

    lines.extend([
        "## Temporal patterns",
        "",
        "- [Daily observed means](eda_daily_trends.svg) are plotted against "
        "calendar time; line segments break at missing days. Its vertical scale "
        "is capped at the daily-mean 99th percentile to keep typical variation "
        "visible; points above that threshold are pinned at the cap.",
        "- [Mean concentration by UTC hour](eda_hourly_profile.svg) summarizes "
        "observed hours only. UTC hours are not Mumbai local time.",
        "- [Mean concentration by UTC weekday](eda_weekly_profile.svg) is a "
        "descriptive comparison of observed weekdays, not a causal effect.",
        "- [Hourly value distributions](eda_distributions.svg) show the range "
        "through each pollutant's 99th percentile; the overflow count is shown "
        "separately so extreme values are not silently hidden.",
        "- Calendar-month means are exported to "
        "`backend/data/eda_monthly_means.csv`. The series spans multiple years "
        "but includes long gaps, so it is insufficient for a reliable seasonal "
        "claim without first addressing sensor-era differences and coverage.",
        "",
        "### UTC weekday means (µg/m³)",
        "",
        "| Pollutant | Weekday | Mean | Hourly observations |",
        "|---|---:|---:|---:|",
    ])
    weekday_names = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
    for row in weekday_profiles:
        lines.append(
            f"| {row['pollutant']} | {weekday_names[row['weekday']]} | "
            f"{row['mean']:.2f} | {row['observations']:,} |"
        )
    lines.extend([
        "",
        f"Calendar-month rows with observations: {len(monthly_means)}. "
        "These summaries remain descriptive because coverage is discontinuous.",
        "",
        "- The time series is discontinuous and has low coverage across its "
        "full span. Do not interpret pooled averages as seasonal trends or "
        "use the hourly profile as a causal daily cycle.",
        "",
        "## Limitations and next checks",
        "",
        "- These are exploratory summaries for one monitoring location and "
        "two pollutants, not an AQI calculation or forecast.",
        "- The current hourly export does not retain sensor IDs. Legacy and "
        "current sensor periods cannot be separated in these summaries; "
        "sensor transitions may affect comparisons.",
        "- IQR flags can include real pollution events. Check source readings "
        "and sensor context before excluding or transforming any values.",
        "- Long missing intervals and uneven coverage must be handled before "
        "time-series model training; this analysis does not impute them.",
        "",
        "## Reproducing this report",
        "",
        "From the repository root in PowerShell, regenerate the hourly input "
        "from the configured database with "
        "`python .\\backend\\scripts\\preprocess_readings.py`, then run "
        "`python .\\backend\\scripts\\exploratory_analysis.py`.",
        "",
    ])
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    records, source_quality = load_hourly_data(DATA_FILE)
    if not records:
        raise RuntimeError(f"No valid hourly observations found in {DATA_FILE}")

    (
        summaries,
        daily_means,
        profiles,
        weekday_profiles,
        monthly_means,
        metadata,
    ) = analyze_records(records)
    write_csv(
        SUMMARY_FILE,
        summaries,
        list(summaries[0].keys()),
    )
    write_csv(
        DAILY_FILE,
        daily_means,
        ["station_id", "pollutant", "date", "hourly_observations", "mean"],
    )
    write_csv(
        BACKEND_DIR / "data" / "eda_weekly_profile.csv",
        weekday_profiles,
        ["station_id", "pollutant", "weekday", "mean", "observations"],
    )
    write_csv(
        BACKEND_DIR / "data" / "eda_monthly_means.csv",
        monthly_means,
        [
            "station_id",
            "pollutant",
            "year_month",
            "observed_days",
            "hourly_observations",
            "mean",
        ],
    )
    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    write_line_chart(
        DAILY_PLOT_FILE,
        "Observed daily mean particulate concentrations",
        {
            pollutant: [
                (datetime.fromisoformat(row["date"]).date(), row["mean"])
                for row in daily_means
                if row["pollutant"] == pollutant
            ]
            for pollutant in ("PM2.5", "PM10")
        },
    )
    write_hourly_profile(HOURLY_PLOT_FILE, profiles)
    write_weekday_profile(WEEKLY_PLOT_FILE, weekday_profiles)
    write_distribution_chart(DISTRIBUTION_PLOT_FILE, records)
    write_report(
        REPORT_FILE,
        summaries,
        metadata,
        source_quality,
        weekday_profiles,
        monthly_means,
    )

    print("EDA completed.")
    print("Summary:", SUMMARY_FILE)
    print("Daily means:", DAILY_FILE)
    print("Report:", REPORT_FILE)
    print(
        "Charts:",
        DAILY_PLOT_FILE,
        HOURLY_PLOT_FILE,
        WEEKLY_PLOT_FILE,
        DISTRIBUTION_PLOT_FILE,
    )
    for row in summaries:
        print(
            f"{row['pollutant']}: n={row['hourly_observations']}, "
            f"coverage={row['completeness_pct']:.2f}%, "
            f"mean={row['mean']:.2f}, median={row['median']:.2f}, "
            f"max={row['maximum']:.2f}, "
            f"IQR flags={row['iqr_outliers']}"
        )
    print("Paired hours:", metadata["paired_hours"])
    print("Invalid rows:", source_quality["rejected_rows"])
    print("Duplicate buckets:", source_quality["duplicate_buckets"])


if __name__ == "__main__":
    main()
