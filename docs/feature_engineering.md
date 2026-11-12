# Forecast feature engineering

The feature builder consumes the UTC hourly export produced from actual
database readings. It creates one training candidate per station, target
pollutant, forecast origin, and available 24-, 48-, or 72-hour target.
Rows use a long layout: `forecast_horizon_hours` identifies the requested
lead time and `target_value` is the observed pollutant value at
`forecast_target_utc`.

## Features

- Pollution lags at 1, 2, 3, 6, 12, 24, 48, and 72 hours for PM2.5 and PM10.
- Past-window means and population standard deviations over 3, 6, 12, 24,
  48, and 72 hours for each pollutant.
- Cyclic hour-of-day, day-of-week, and day-of-year features for both the
  forecast origin and target time, with UTC explicitly named.
- Station ID, target pollutant, and forecast horizon as row identifiers.
- The target pollutant's observed value at the forecast origin, for persistence
  and seasonal-naive baseline predictions.

Rolling windows include the observation at the forecast origin and do not
include later readings. Lag features refer to strictly earlier hours. Candidate
rows are omitted unless the target pollutant has all configured lags and
rolling windows continuously observed, as well as an actual target observation
at that horizon. Missing hours are not interpolated. The other pollutant's
lag/rolling fields remain empty if its history is unavailable; any imputation
must be fitted using training data only.

## Important limitations

The hourly source does not preserve sensor IDs, weather, or a sensor-era
indicator. The legacy and current OpenAQ sensors therefore cannot yet be
separated in these features. This dataset also has long observation gaps and
only about 20% full-span hourly coverage. The exported rows are an engineering
artifact, not evidence that these data are suitable for training or that one
model can generalize across sensor changes.

The feature file is a local generated artifact and is excluded by the
`backend/data/*.csv` ignore rule. Do not commit generated datasets.

## PowerShell

From the repository root, refresh the hourly export and build the features:

```powershell
python .\backend\scripts\preprocess_readings.py
python .\backend\scripts\engineer_features.py
python -m pytest .\backend\tests\test_feature_engineering.py -q
```

The builder reports row counts by target pollutant, skipped candidates by
reason, and the path to `backend/data/forecast_features.csv`.
