# Forecast baseline models

Phase 5 begins with two transparent, untrained reference forecasts:

- **Persistence**: predict the value observed at the forecast origin.
- **24-hour seasonal naive**: repeat the latest observed value in the daily
  season corresponding to the target hour.

The requested evaluation horizons are exactly 24, 48, and 72 hours. At those
whole-day horizons, the latest prior observation for the matching daily season
is the origin value. Therefore these two baseline predictions are identical
for this horizon set; the report records both names but does not treat them as
independent performance comparisons.

`evaluate_baselines.py` evaluates held-out examples using an 80/20 chronological
split separately for each station/pollutant. It purges training examples whose
target reaches the split cutoff, then leaves a 72-hour embargo before test
origins so forecast target windows do not overlap the boundary. It reports MAE,
RMSE, and signed bias by pollutant and horizon. MAPE is omitted because
zero-valued readings make it unsuitable.
The split is calculated separately for each pollutant, so their held-out
periods may differ and their scores should not be compared as if measured over
the same dates.

## Data caveat

With the current strict 72-hour feature completeness rule, generated forecast
examples cover the legacy sensor period only. Recent current-sensor data do not
produce enough consecutive hours for feature rows. The resulting scores are
exploratory baselines, not evidence of cross-sensor generalization or
production readiness. Sensor IDs are not retained in the hourly export, and
coverage is sparse; no fitted forecasting model is included in this phase.

Metrics and feature CSVs are generated local artifacts ignored by Git.

## PowerShell

From the repository root:

```powershell
python .\backend\scripts\preprocess_readings.py
python .\backend\scripts\engineer_features.py
python .\backend\scripts\evaluate_baselines.py
python -m pytest .\backend\tests\test_baseline_evaluation.py -q
```

Outputs:

- `backend/data/baseline_metrics.csv`
- `docs/baseline_results.md`
