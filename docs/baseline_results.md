# Persistence and seasonal-naive baselines

Evaluation uses generated forecast examples from the hourly dataset. For each station and pollutant, unique forecast origins are sorted chronologically; the earliest 80% define the training period. Training examples whose labels reach the cutoff are purged, and the test starts 72 hours after it to prevent overlapping target windows.

## Data and split

- Training examples after purging: 5,530.
- Held-out examples: 1,235.
- Metrics are reported separately by pollutant and forecast horizon.
- Metrics: MAE, RMSE, and signed bias (prediction minus actual), in µg/m³.
- MAPE is omitted because it is inappropriate for zero/near-zero values.

| Pollutant | Unique origins | Cutoff (UTC) | Test starts (UTC) | Train rows | Test rows |
|---|---:|---|---|---:|---:|
| PM10 | 876 | 2020-02-16T18:00:00+00:00 | 2020-02-19T18:00:00+00:00 | 1,764 | 376 |
| PM2.5 | 1,721 | 2022-04-26T16:00:00+00:00 | 2022-04-29T16:00:00+00:00 | 3,766 | 859 |

## Held-out results

| Pollutant | Horizon (h) | Baseline | Samples | MAE | RMSE | Bias |
|---|---:|---|---:|---:|---:|---:|
| PM10 | 24 | persistence | 139 | 12.521 | 19.308 | 1.954 |
| PM10 | 24 | seasonal_naive_24h | 139 | 12.521 | 19.308 | 1.954 |
| PM10 | 48 | persistence | 130 | 23.548 | 34.640 | 11.029 |
| PM10 | 48 | seasonal_naive_24h | 130 | 23.548 | 34.640 | 11.029 |
| PM10 | 72 | persistence | 107 | 34.511 | 46.605 | 19.195 |
| PM10 | 72 | seasonal_naive_24h | 107 | 34.511 | 46.605 | 19.195 |
| PM2.5 | 24 | persistence | 295 | 10.806 | 18.795 | 1.549 |
| PM2.5 | 24 | seasonal_naive_24h | 295 | 10.806 | 18.795 | 1.549 |
| PM2.5 | 48 | persistence | 280 | 12.423 | 19.279 | 1.896 |
| PM2.5 | 48 | seasonal_naive_24h | 280 | 12.423 | 19.279 | 1.896 |
| PM2.5 | 72 | persistence | 284 | 15.974 | 26.931 | -4.301 |
| PM2.5 | 72 | seasonal_naive_24h | 284 | 15.974 | 26.931 | -4.301 |

The 24-hour seasonal-naive forecast repeats the latest observed value from the same daily season that is available at forecast origin. For the evaluated 24-, 48-, and 72-hour horizons, this resolves to the origin value, so it is mathematically identical to persistence. Both are shown for clarity, not as independent benchmarks.

## Limitations

Each pollutant has its own chronological cutoff because valid origins differ. The resulting PM10 and PM2.5 test periods do not align and their scores should not be compared as if measured over the same dates.
The held-out feature rows currently cover the legacy sensor era only; current sensor-era examples do not meet the feature builder's strict 72-hour completeness requirement. These results therefore do not measure cross-sensor generalization, and the small, gappy dataset is not sufficient to claim a production-ready forecast. Metrics are benchmark references only; no model has been fitted.

The feature CSV and metrics CSV are generated local artifacts and are not committed.
