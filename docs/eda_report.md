# Exploratory data analysis

Source: `backend/data/clean_hourly_readings.csv`, generated from database readings using UTC hourly averages. Daily means are calculated only from observed hourly values; missing hours are not interpolated.

## Data profile

- Valid hourly rows: 25,921
- Duplicate hourly buckets skipped: 0
- Invalid rows skipped: 0
- Paired PM2.5/PM10 hours: 12,733
- Paired-hour Pearson correlation: 0.127

## Pollutant summaries

### PM10 (station 2)

- Observations: 12,775; span: 2019-06-28T05:00:00+00:00 to 2026-11-06T23:00:00+00:00.
- Hourly coverage over the inclusive observed span: 19.80% (51,756 of 64,531 hours missing).
- Mean / median: 113.32 / 67.00 µg/m³; Q1–Q3: 37.22–120.00 µg/m³.
- Minimum / maximum: 0.00 / 1000.00 µg/m³; zero-valued hours: 28.
- Tukey 1.5×IQR review flags: 640. These are candidates for inspection, not automatically invalid data.

### PM2.5 (station 2)

- Observations: 13,146; span: 2019-06-28T05:00:00+00:00 to 2026-11-06T23:00:00+00:00.
- Hourly coverage over the inclusive observed span: 20.37% (51,385 of 64,531 hours missing).
- Mean / median: 69.61 / 30.50 µg/m³; Q1–Q3: 15.00–65.17 µg/m³.
- Minimum / maximum: 0.00 / 985.00 µg/m³; zero-valued hours: 53.
- Tukey 1.5×IQR review flags: 518. These are candidates for inspection, not automatically invalid data.

## Temporal patterns

- [Daily observed means](eda_daily_trends.svg) are plotted against calendar time; line segments break at missing days. Its vertical scale is capped at the daily-mean 99th percentile to keep typical variation visible; points above that threshold are pinned at the cap.
- [Mean concentration by UTC hour](eda_hourly_profile.svg) summarizes observed hours only. UTC hours are not Mumbai local time.
- [Mean concentration by UTC weekday](eda_weekly_profile.svg) is a descriptive comparison of observed weekdays, not a causal effect.
- [Hourly value distributions](eda_distributions.svg) show the range through each pollutant's 99th percentile; the overflow count is shown separately so extreme values are not silently hidden.
- Calendar-month means are exported to `backend/data/eda_monthly_means.csv`. The series spans multiple years but includes long gaps, so it is insufficient for a reliable seasonal claim without first addressing sensor-era differences and coverage.

### UTC weekday means (µg/m³)

| Pollutant | Weekday | Mean | Hourly observations |
|---|---:|---:|---:|
| PM10 | Monday | 109.98 | 1,784 |
| PM10 | Tuesday | 111.93 | 1,855 |
| PM10 | Wednesday | 123.58 | 1,827 |
| PM10 | Thursday | 125.50 | 1,882 |
| PM10 | Friday | 109.55 | 1,852 |
| PM10 | Saturday | 107.14 | 1,830 |
| PM10 | Sunday | 104.78 | 1,745 |
| PM2.5 | Monday | 76.55 | 1,852 |
| PM2.5 | Tuesday | 67.64 | 1,887 |
| PM2.5 | Wednesday | 69.54 | 1,869 |
| PM2.5 | Thursday | 60.76 | 1,943 |
| PM2.5 | Friday | 56.38 | 1,898 |
| PM2.5 | Saturday | 76.50 | 1,899 |
| PM2.5 | Sunday | 80.85 | 1,798 |

Calendar-month rows with observations: 86. These summaries remain descriptive because coverage is discontinuous.

- The time series is discontinuous and has low coverage across its full span. Do not interpret pooled averages as seasonal trends or use the hourly profile as a causal daily cycle.

## Limitations and next checks

- These are exploratory summaries for one monitoring location and two pollutants, not an AQI calculation or forecast.
- The current hourly export does not retain sensor IDs. Legacy and current sensor periods cannot be separated in these summaries; sensor transitions may affect comparisons.
- IQR flags can include real pollution events. Check source readings and sensor context before excluding or transforming any values.
- Long missing intervals and uneven coverage must be handled before time-series model training; this analysis does not impute them.

## Reproducing this report

From the repository root in PowerShell, regenerate the hourly input from the configured database with `python .\backend\scripts\preprocess_readings.py`, then run `python .\backend\scripts\exploratory_analysis.py`.
