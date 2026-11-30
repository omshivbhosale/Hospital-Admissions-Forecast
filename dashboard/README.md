# Power BI dashboard

The pipeline writes every table the dashboard needs to `dashboard/tables/`. Rerun
`python -m scripts.run_pipeline --final` each week, then refresh the report.

## Tables

| Table | One row per | Key columns |
|---|---|---|
| `states.csv` | state (50 + DC) | `jurisdiction`, `state_name`, `hhs_region` |
| `actuals.csv` | state, week, virus | `admissions`, `in_reporting_gap`, `pct_hospitals_reporting` |
| `forecast_next4.csv` | state, virus, horizon (from the latest week) | `forecast`, `lo80`, `hi80`, `lo95`, `hi95`, `last_value` |
| `predictions.csv` | season, state, virus, horizon, origin week | `actual`, `forecast`, `lo80` to `hi95`, `b1`, `b2` |
| `scores.csv` | season, virus, horizon, slice | `model_mae`, `b1_mae`, `coverage80`, `coverage95`, `share_of_states_won`, `gain_ci_lo`, `gain_ci_hi` |

**Relationships:** `states[jurisdiction]` one-to-many to `jurisdiction` in `actuals`, `forecast_next4` and
`predictions`. `scores` stands alone. Set every `*_week` and `week` column to type Date.

## Measures (DAX)

These recompute from rows, so every slicer (state, virus, season, horizon) works:

```
Forecast in 2 weeks = CALCULATE(SUM(forecast_next4[forecast]), forecast_next4[horizon] = 2)
Last reported week = CALCULATE(SUM(forecast_next4[last_value]), forecast_next4[horizon] = 2)
Change in 2 weeks % = DIVIDE([Forecast in 2 weeks] - [Last reported week], [Last reported week])

MAE model = AVERAGEX(predictions, ABS(predictions[actual] - predictions[forecast]))
MAE last value (B1) = AVERAGEX(predictions, ABS(predictions[actual] - predictions[b1]))
Coverage 80% = AVERAGEX(predictions, IF(predictions[actual] >= predictions[lo80] && predictions[actual] <= predictions[hi80], 1, 0))
Coverage 95% = AVERAGEX(predictions, IF(predictions[actual] >= predictions[lo95] && predictions[actual] <= predictions[hi95], 1, 0))
```

## Pages

1. **Next 4 weeks.** Slicers: `state_name`, `virus`. A line chart of the last 26 weeks of `actuals`
   followed by `forecast_next4` (forecast plus the 80% and 95% bounds as lighter lines). Cards:
   *Forecast in 2 weeks*, its 80% range, and *Last reported week*.
2. **Which states are rising.** A filled map or a sorted bar chart of *Change in 2 weeks %* by state,
   for the selected virus.
3. **Can you trust it.** Slicers: `season`, `virus`. Columns of *MAE model* vs *MAE last value (B1)* by
   horizon; *Coverage 80%* and *Coverage 95%* by horizon with constant lines at 0.80 and 0.95; and a
   backtest line chart for one state (actual vs the 2-week-ahead forecast with its band).

Add a text box on page 3: forecasts are a portfolio project, not guidance for real capacity decisions.

Save screenshots of each page to `dashboard/screenshots/` for the README.
