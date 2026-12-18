# Results: weekly hospital admissions forecasting (COVID-19, influenza, RSV)

This document reports what the forecasting pipeline achieved, including where it failed. It is a portfolio
project, not a clinical or public-health tool. Do not use these forecasts for staffing or patient-care decisions.

Every number below comes from `reports/`, written by `python -m scripts.run_pipeline --final` on the
2026-11-29 download (`reports/data_summary.json`).

## Data and scope

- **Source:** CDC NHSN Weekly Hospital Respiratory Data, pulled from the Socrata API (dataset `ua7e-t2fy`):
  21,976 rows, 67 jurisdictions, weeks from 2020-08-08 to 2026-11-14.
- **Series:** weekly new hospital admissions for COVID-19, influenza and RSV.
- **Pool:** the 50 states and DC. Territories, the national total and the HHS regions are excluded.
- **Horizons:** 1 to 4 weeks ahead.
- **Reporting gap:** May 1 to October 31, 2024 had voluntary reporting (about 35% of hospitals reporting,
  against about 94% in comparable weeks). Those weeks are flagged, masked to missing for features, and never
  used as targets or scored.

## How the forecasts are made

- **Model:** pooled LightGBM quantile regression, one set of models per horizon, trained across all states
  with state as a categorical feature. Features: the current value, lags of 1–4 and 52 weeks, a 4-week mean,
  4-week growth and week of year, all on log1p counts. Quantiles 0.025, 0.1, 0.5, 0.9 and 0.975 give the
  median forecast and the 80% and 95% intervals; quantiles are sorted per row so they never cross.
- **Rolling origin with refits:** within each season the models are refit every 4 weeks, and each refit uses
  only targets already reported at that point. `tests/test_rolling.py` checks this.
- **Interval calibration (CQR):** each season's intervals are shifted by an offset estimated on the season
  before it, from forecasts made by the same rolling procedure. A season never sets its own offset.

| Season (target weeks) | Window | Used for |
|---|---|---|
| Calibration | 2023-11-01 to 2024-04-30 | Interval offsets for validation |
| Validation | 2024-11-01 to 2025-10-31 | Every modeling choice; interval offsets for test |
| Test | 2025-11-01 to 2026-10-31 | Final scores; interval offsets for live forecasts |
| Live | from 2026-11-01 | Forecasts logged before CDC reports the weeks, scored as CDC reports them |

**Baselines:** B1 carries the last reported value forward; B2 uses the same week one year earlier.

**How rows are compared:** a forecast counts when its origin and target weeks are reported and outside the 2024
gap. The model and B1 are scored on all those rows. B2 needs the week one year before the target, which is
missing for targets in May–October 2025, so B2 is compared with the model on that subset separately (below).
The bootstrap interval resamples whole weeks, because states in the same week share an epidemic.

**WIS** is the weighted interval score, the metric the CDC forecast hubs use to score forecasts. It scores the
median and both intervals together, in admissions (lower is better): an interval that is too wide is penalized
for its width, one that is too narrow for the outcomes it misses. Here it uses the median and the 80% and 95%
intervals. For a point forecast it equals the absolute error.

## Test season (2,703 state-weeks per horizon)

**A second look:** the first version of this pipeline (v1) had already scored this season once. The changes in
this version were made to fix methodological problems found in a code review, not to raise test scores, but the
test season is no longer untouched. v1's locked numbers are kept in `reports/v1_test_scores.json`, and the live
forecast log is the clean check from here on.

| Virus | Weeks ahead | Model MAE | B1 MAE | Model / B1 | B1 − model, 95% CI | States where model wins | 80% coverage | 95% coverage | WIS |
|---|---|---|---|---|---|---|---|---|---|
| COVID-19 | 1 | 10.8 | 13.1 | 0.83 | 1.3 to 3.5 | 96% | 0.796 | 0.933 | 5.2 |
| COVID-19 | 2 | 14.8 | 19.6 | 0.75 | 2.8 to 7.3 | 92% | 0.791 | 0.943 | 7.3 |
| COVID-19 | 3 | 20.7 | 26.2 | 0.79 | 1.0 to 9.8 | 78% | 0.781 | 0.949 | 10.4 |
| COVID-19 | 4 | 29.8 | 32.4 | 0.92 | -6.7 to 10.2 | 63% | 0.762 | 0.951 | 14.9 |
| Influenza | 1 | 29.7 | 40.2 | 0.74 | 4.2 to 18.4 | 100% | 0.840 | 0.966 | 13.6 |
| Influenza | 2 | 51.3 | 69.4 | 0.74 | 7.2 to 29.6 | 98% | 0.849 | 0.982 | 22.4 |
| Influenza | 3 | 67.4 | 92.4 | 0.73 | 12.7 to 38.5 | 94% | 0.873 | 0.985 | 30.3 |
| Influenza | 4 | 80.3 | 109.9 | 0.73 | 17.2 to 43.9 | 92% | 0.889 | 0.992 | 37.5 |
| RSV | 1 | 9.0 | 10.3 | 0.87 | 0.6 to 2.2 | 94% | 0.912 | 0.995 | 5.1 |
| RSV | 2 | 12.2 | 15.6 | 0.78 | 1.5 to 5.6 | 88% | 0.933 | 0.998 | 7.3 |
| RSV | 3 | 14.8 | 20.9 | 0.71 | 3.6 to 8.9 | 100% | 0.952 | 0.999 | 10.2 |
| RSV | 4 | 17.5 | 26.2 | 0.67 | 4.9 to 12.5 | 100% | 0.970 | 1.000 | 15.0 |

## Validation season

| Virus | Weeks ahead | Model MAE | B1 MAE | Model / B1 | B1 − model, 95% CI | States where model wins | 80% coverage | 95% coverage | WIS |
|---|---|---|---|---|---|---|---|---|---|
| COVID-19 | 1 | 25.2 | 25.8 | 0.98 | -2.3 to 3.4 | 53% | 0.729 | 0.927 | 11.6 |
| COVID-19 | 2 | 40.1 | 38.4 | 1.05 | -7.3 to 3.6 | 45% | 0.744 | 0.910 | 18.0 |
| COVID-19 | 3 | 60.0 | 51.1 | 1.17 | -19.4 to 1.9 | 35% | 0.736 | 0.894 | 27.0 |
| COVID-19 | 4 | 81.4 | 62.0 | 1.31 | -34.9 to -4.2 | 27% | 0.725 | 0.874 | 37.1 |
| Influenza | 1 | 52.5 | 54.9 | 0.96 | -7.8 to 12.2 | 86% | 0.840 | 0.958 | 27.8 |
| Influenza | 2 | 86.2 | 98.0 | 0.88 | -7.3 to 30.5 | 94% | 0.851 | 0.942 | 44.7 |
| Influenza | 3 | 116.0 | 136.5 | 0.85 | -9.9 to 50.5 | 96% | 0.883 | 0.950 | 56.4 |
| Influenza | 4 | 137.9 | 171.7 | 0.80 | -5.3 to 76.4 | 100% | 0.896 | 0.967 | 61.4 |
| RSV | 1 | 21.6 | 15.4 | 1.40 | -11.6 to -1.5 | 33% | 0.602 | 0.813 | 13.7 |
| RSV | 2 | 32.2 | 24.9 | 1.29 | -15.2 to -0.5 | 27% | 0.529 | 0.769 | 21.4 |
| RSV | 3 | 45.0 | 33.8 | 1.33 | -21.4 to -1.4 | 10% | 0.515 | 0.767 | 29.7 |
| RSV | 4 | 55.6 | 42.5 | 1.31 | -23.8 to -3.3 | 12% | 0.457 | 0.727 | 39.7 |

RSV intervals were not calibrated on validation: the calibration season has too little RSV history (about 230
forecasts per horizon, below the 500-row minimum), so these are raw model intervals.

## What the two seasons say together

- **Influenza** is the most consistent result: the model beat B1 at every horizon in both seasons, in 86–100% of
  states. On validation the bootstrap intervals still include zero, so that season alone does not establish
  the gain.
- **COVID-19 and RSV disagree between seasons.** On test the model beat B1 at every horizon. On validation it
  was no better than B1 for COVID-19 at 1 week and worse at 2–4 weeks (significantly at 4), and worse than B1
  for RSV at every horizon. A rule that picked a method per virus and horizon from validation would have kept
  B1 for COVID-19 at 2–4 weeks and for all of RSV, and would have done worse on test.
- **Takeaway:** with one validation and one test season, the model's advantage over carrying the last value
  forward is established only for influenza. More seasons, starting with the live log, are needed for the rest.

## Against the CDC forecast hub ensembles

The standard benchmark for this target is the CDC's own ensemble forecasts, which combine the forecasts of the
teams submitting to each hub: FluSight for influenza, and the COVID-19 and RSV Forecast Hub ensembles. They
forecast the same NHSN state admissions, 0–3 weeks after their reference date, which is 1–4 weeks after the
last reported week, so they line up with this project's horizons 1–4 (`src/hubs.py`).

Both are scored against the same reported admissions, on the state-weeks where both have a forecast, with the
median and the 80% and 95% intervals (the ensembles' 0.1/0.9 and 0.025/0.975 quantiles). The ensembles only
forecast during each respiratory season, so there are fewer weeks than in the tables above, and those weeks are
the busy ones, which is why the MAEs are higher. A row needs at least 10 shared weeks; the RSV hub started in
fall 2025, so RSV is compared on test only. Below 1 in "Model / ensemble WIS" means this model scored better.

**Not a like-for-like race:** the ensembles were made in real time, from data as first reported. This project's
backtests use the 2026-11-29 download, after NHSN's revisions, as inputs. That favors this model by an unknown
amount, so a near-tie here should be read as "in the same range", not as a win.

**Test season:**

| Virus | Weeks ahead | Shared weeks | Model MAE | Ensemble MAE | Model WIS | Ensemble WIS | Model / ensemble WIS | Ensemble − model WIS, 95% CI | 80% coverage: model / ensemble | 95% coverage: model / ensemble |
|---|---|---|---|---|---|---|---|---|---|---|
| COVID-19 | 1 | 50 | 10.9 | 13.2 | 5.2 | 6.0 | 0.87 | 0.3 to 1.4 | 0.80 / 0.78 | 0.93 / 0.93 |
| COVID-19 | 2 | 49 | 14.5 | 17.3 | 7.2 | 7.8 | 0.92 | -0.2 to 1.5 | 0.80 / 0.81 | 0.94 / 0.95 |
| COVID-19 | 3 | 48 | 17.8 | 21.7 | 9.3 | 9.7 | 0.96 | -0.6 to 1.5 | 0.82 / 0.82 | 0.95 / 0.95 |
| COVID-19 | 4 | 47 | 21.3 | 25.2 | 11.5 | 11.2 | 1.03 | -1.3 to 0.9 | 0.82 / 0.81 | 0.96 / 0.95 |
| Influenza | 1 | 32 | 45.4 | 48.4 | 20.6 | 22.0 | 0.94 | -2.0 to 5.4 | 0.83 / 0.82 | 0.96 / 0.95 |
| Influenza | 2 | 31 | 81.7 | 83.1 | 35.2 | 39.0 | 0.90 | -3.9 to 12.7 | 0.83 / 0.78 | 0.98 / 0.91 |
| Influenza | 3 | 30 | 109.3 | 109.8 | 48.5 | 54.8 | 0.89 | -5.7 to 19.9 | 0.85 / 0.76 | 0.99 / 0.89 |
| Influenza | 4 | 29 | 131.8 | 127.3 | 60.7 | 64.8 | 0.94 | -12.5 to 22.6 | 0.86 / 0.76 | 0.99 / 0.87 |
| RSV | 1 | 34 | 12.2 | 15.1 | 7.0 | 6.8 | 1.02 | -0.7 to 0.4 | 0.91 / 0.78 | 1.00 / 0.93 |
| RSV | 2 | 33 | 17.1 | 19.5 | 10.3 | 8.8 | 1.17 | -2.5 to -0.6 | 0.92 / 0.76 | 1.00 / 0.92 |
| RSV | 3 | 32 | 21.3 | 25.6 | 14.5 | 11.8 | 1.23 | -4.8 to -0.3 | 0.94 / 0.70 | 1.00 / 0.88 |
| RSV | 4 | 31 | 25.9 | 29.9 | 21.4 | 14.2 | 1.51 | -10.5 to -3.9 | 0.96 / 0.66 | 1.00 / 0.85 |

**Validation season:**

| Virus | Weeks ahead | Shared weeks | Model MAE | Ensemble MAE | Model WIS | Ensemble WIS | Model / ensemble WIS | Ensemble − model WIS, 95% CI | 80% coverage: model / ensemble | 95% coverage: model / ensemble |
|---|---|---|---|---|---|---|---|---|---|---|
| COVID-19 | 1 | 44 | 23.8 | 29.4 | 10.8 | 13.6 | 0.79 | 0.8 to 5.1 | 0.76 / 0.75 | 0.94 / 0.93 |
| COVID-19 | 2 | 44 | 37.6 | 36.8 | 16.7 | 16.8 | 1.00 | -3.0 to 3.7 | 0.78 / 0.81 | 0.93 / 0.94 |
| COVID-19 | 3 | 44 | 56.7 | 45.3 | 25.4 | 20.4 | 1.24 | -9.8 to -0.1 | 0.76 / 0.82 | 0.92 / 0.95 |
| COVID-19 | 4 | 44 | 80.4 | 52.1 | 36.3 | 23.7 | 1.53 | -20.4 to -5.0 | 0.73 / 0.83 | 0.88 / 0.95 |
| Influenza | 1 | 27 | 83.7 | 83.9 | 43.7 | 44.2 | 0.99 | -7.1 to 9.9 | 0.82 / 0.75 | 0.94 / 0.85 |
| Influenza | 2 | 27 | 132.9 | 120.0 | 66.0 | 67.2 | 0.98 | -11.5 to 17.2 | 0.80 / 0.72 | 0.92 / 0.83 |
| Influenza | 3 | 27 | 177.5 | 153.8 | 84.8 | 87.9 | 0.96 | -15.5 to 23.2 | 0.83 / 0.70 | 0.93 / 0.81 |
| Influenza | 4 | 27 | 214.5 | 189.4 | 95.4 | 111.6 | 0.86 | -6.7 to 41.5 | 0.84 / 0.68 | 0.95 / 0.78 |

- **Influenza:** WIS 6–11% lower than FluSight at every horizon on test and 1–14% lower on validation, but no
  difference is clear of zero. The gain is in the intervals, not the median: FluSight's 80% intervals covered
  only 0.68–0.82 of outcomes, and its medians were closer than this model's at 2–4 weeks on validation and at
  4 weeks on test.
- **COVID-19:** clearly better than the ensemble at 1 week in both seasons. On test, level at 2–4 weeks. On
  validation, clearly worse at 3 and 4 weeks, the same weakness as against the last-value baseline.
- **RSV:** the medians were more accurate than the ensemble's at every horizon (MAE 12.2 vs 15.1 at 1 week),
  but the intervals were far too wide (80% coverage 0.91–0.96), so WIS is clearly worse at 2–4 weeks. The next
  section explains why.

## Why the COVID-19 and RSV intervals miss their targets

Calibration is already per virus and horizon: each one gets its own offset, estimated on the season before
(`reports/calibration.json`). The misses come from seasons differing, not from pooling viruses. The table shows,
for the 80% interval on test, how often the raw model interval covered the outcome in the season the offset was
learned on and in the test season, the offset that was used, and the offset test would have needed. The last
column is computed in hindsight to explain the miss; it was not used for any forecast
(`reports/interval_diagnosis.json`).

| Virus | Weeks ahead | Raw 80% coverage on validation | Raw 80% coverage on test | Offset used (set on validation) | Offset test needed (hindsight) | Final 80% coverage on test |
|---|---|---|---|---|---|---|
| COVID-19 | 1 | 0.70 | 0.71 | 0.06 | 0.07 | 0.80 |
| COVID-19 | 2 | 0.68 | 0.66 | 0.12 | 0.13 | 0.79 |
| COVID-19 | 3 | 0.63 | 0.60 | 0.20 | 0.22 | 0.78 |
| COVID-19 | 4 | 0.58 | 0.55 | 0.27 | 0.35 | 0.76 |
| Influenza | 1 | 0.68 | 0.72 | 0.12 | 0.07 | 0.84 |
| Influenza | 2 | 0.63 | 0.70 | 0.23 | 0.13 | 0.85 |
| Influenza | 3 | 0.57 | 0.66 | 0.40 | 0.23 | 0.87 |
| Influenza | 4 | 0.51 | 0.62 | 0.58 | 0.32 | 0.89 |
| RSV | 1 | 0.60 | 0.73 | 0.23 | 0.06 | 0.91 |
| RSV | 2 | 0.53 | 0.69 | 0.40 | 0.12 | 0.93 |
| RSV | 3 | 0.51 | 0.67 | 0.62 | 0.17 | 0.95 |
| RSV | 4 | 0.46 | 0.64 | 0.85 | 0.25 | 0.97 |

- **RSV (too wide):** validation was a much harder RSV season for the model (raw coverage 0.46–0.60) than test
  (0.64–0.73), so the offsets learned on validation were 3–4 times larger than test needed.
- **COVID-19 (slightly too narrow):** test was a little harder than validation, so the offsets were a little
  too small, most at 4 weeks (0.27 used vs 0.35 needed), where 80% coverage drops to 0.76.
- **Influenza (too wide):** the same pattern as RSV, smaller.
- **The same mechanism on validation:** COVID-19 intervals there covered only 0.72–0.74, because the offsets
  came from a calmer calibration season; RSV was not calibrated at all (too little history).
- **A possible fix, not applied:** set the offset from a rolling window of the most recent forecasts instead of
  the whole previous season, so it follows a season as it changes. Choosing it now would mean a third look at
  the test season, so it is left for the live log to judge.

## Intervals: v1 vs this version (test season)

| Virus | Weeks ahead | v1 model MAE | v2 model MAE | v1 80% coverage | v2 80% coverage | v2 95% coverage |
|---|---|---|---|---|---|---|
| COVID-19 | 1 | 11.0 | 10.8 | 0.68 | 0.80 | 0.93 |
| COVID-19 | 2 | 15.0 | 14.8 | 0.66 | 0.79 | 0.94 |
| COVID-19 | 3 | 20.8 | 20.7 | 0.65 | 0.78 | 0.95 |
| COVID-19 | 4 | 28.2 | 29.8 | 0.61 | 0.76 | 0.95 |
| Influenza | 1 | 31.6 | 29.7 | 0.92 | 0.84 | 0.97 |
| Influenza | 2 | 54.1 | 51.3 | 0.93 | 0.85 | 0.98 |
| Influenza | 3 | 70.9 | 67.4 | 0.96 | 0.87 | 0.98 |
| Influenza | 4 | 85.3 | 80.3 | 0.96 | 0.89 | 0.99 |
| RSV | 1 | not scored | 9.0 | not scored | 0.91 | 1.00 |
| RSV | 2 | not scored | 12.2 | not scored | 0.93 | 1.00 |
| RSV | 3 | not scored | 14.8 | not scored | 0.95 | 1.00 |
| RSV | 4 | not scored | 17.5 | not scored | 0.97 | 1.00 |

- **COVID-19** 80% coverage moved from 0.61–0.68 to 0.76–0.80, and 95% coverage is 0.93–0.95.
- **Influenza** intervals are still too wide: 80% coverage 0.84–0.89 and 95% coverage 0.97–0.99.
- **RSV** intervals are far too wide on test (80% coverage 0.91–0.97). Their offsets came from validation, where
  the raw RSV intervals covered only 0.46–0.60, so the correction overshot.
- Point accuracy changed little from v1: slightly better everywhere except COVID-19 at 4 weeks (29.8 vs 28.2).

## Same-week-last-season baseline (B2)

B2 is far behind on both seasons. On test every row has a B2 value; on validation only targets from November 2024
to April 2025 do.

**Test:**

| Virus | Weeks ahead | Rows | Model MAE (same rows) | B2 MAE |
|---|---|---|---|---|
| COVID-19 | 1 | 2,703 | 10.8 | 86.1 |
| COVID-19 | 2 | 2,703 | 14.8 | 86.1 |
| COVID-19 | 3 | 2,703 | 20.7 | 86.1 |
| COVID-19 | 4 | 2,703 | 29.8 | 86.1 |
| Influenza | 1 | 2,703 | 29.7 | 132.0 |
| Influenza | 2 | 2,703 | 51.3 | 132.0 |
| Influenza | 3 | 2,703 | 67.4 | 132.0 |
| Influenza | 4 | 2,703 | 80.3 | 132.0 |
| RSV | 1 | 2,703 | 9.0 | 33.8 |
| RSV | 2 | 2,703 | 12.2 | 33.8 |
| RSV | 3 | 2,703 | 14.8 | 33.8 |
| RSV | 4 | 2,703 | 17.5 | 33.8 |

**Validation:**

| Virus | Weeks ahead | Rows | Model MAE (same rows) | B2 MAE |
|---|---|---|---|---|
| COVID-19 | 1 | 1,275 | 29.9 | 209.8 |
| COVID-19 | 2 | 1,224 | 39.4 | 210.0 |
| COVID-19 | 3 | 1,173 | 45.5 | 209.4 |
| COVID-19 | 4 | 1,122 | 53.7 | 207.2 |
| Influenza | 1 | 1,275 | 102.4 | 259.0 |
| Influenza | 2 | 1,224 | 173.7 | 268.8 |
| Influenza | 3 | 1,173 | 239.7 | 279.1 |
| Influenza | 4 | 1,122 | 291.5 | 290.0 |
| RSV | 1 | 887 | 43.4 | 147.8 |
| RSV | 2 | 884 | 68.4 | 148.2 |
| RSV | 3 | 882 | 99.1 | 148.4 |
| RSV | 4 | 877 | 124.1 | 148.9 |

## Michigan (test season)

Michigan is reported as a slice of the same test run; nothing was tuned on it.

| Virus | Weeks ahead | Weeks scored | Model MAE | B1 MAE | Model / B1 | B1 − model, 95% CI | 80% coverage | 95% coverage |
|---|---|---|---|---|---|---|---|---|
| COVID-19 | 1 | 53 | 20.5 | 27.1 | 0.76 | 0.4 to 14.6 | 0.755 | 0.887 |
| COVID-19 | 2 | 53 | 30.2 | 43.7 | 0.69 | 6.8 to 21.8 | 0.792 | 0.887 |
| COVID-19 | 3 | 53 | 44.6 | 59.0 | 0.76 | 1.3 to 29.1 | 0.755 | 0.906 |
| COVID-19 | 4 | 53 | 61.2 | 71.9 | 0.85 | -6.9 to 27.1 | 0.717 | 0.943 |
| Influenza | 1 | 53 | 33.9 | 54.3 | 0.62 | 7.2 to 37.9 | 0.868 | 0.962 |
| Influenza | 2 | 53 | 66.4 | 88.3 | 0.75 | -2.6 to 50.1 | 0.849 | 0.981 |
| Influenza | 3 | 53 | 108.0 | 121.2 | 0.89 | -26.5 to 49.6 | 0.906 | 0.981 |
| Influenza | 4 | 53 | 140.6 | 141.2 | 1.00 | -43.6 to 39.4 | 0.943 | 0.981 |
| RSV | 1 | 53 | 15.2 | 16.4 | 0.93 | -1.1 to 3.9 | 0.868 | 0.962 |
| RSV | 2 | 53 | 19.9 | 25.6 | 0.78 | 1.5 to 10.5 | 0.887 | 0.981 |
| RSV | 3 | 53 | 24.6 | 35.9 | 0.69 | 4.5 to 18.1 | 0.924 | 0.981 |
| RSV | 4 | 53 | 30.5 | 45.0 | 0.68 | 5.9 to 23.8 | 0.924 | 1.000 |

## Live evaluation

The pipeline saves each week's forward forecasts to `forecasts/log/` before CDC reports the target weeks, and never
overwrites a saved week. `reports/live_scores.json` scores them as CDC reports those weeks. The first log is from
origin 2026-11-14 (612 forecasts: 51 jurisdictions, 3 viruses, 4 horizons; no target week had been reported yet
when it was saved on 2026-11-29, although the first two target weeks had already ended). From December 2026 a
GitHub Action does this every Friday; current scores are in [LIVE.md](LIVE.md).

## Limitations

- **One season each** for validation and test, and they disagree for COVID-19 and RSV.
- **The test season was seen before** by v1; see the note above.
- **Intervals are not well calibrated for influenza and RSV**: a single offset per virus and horizon, set on
  the previous season, cannot follow changes in how volatile a season is (see "Why the COVID-19 and RSV
  intervals miss their targets").
- **No classical model in the comparison.** Holt-Winters was explored in `notebooks/01_data_exploration.ipynb`
  on Michigan COVID-19 only and is not part of the scored pipeline.
- **Data revisions:** NHSN revises recent weeks. The backtests use the data as downloaded on 2026-11-29, not what
  was known at each forecast date. This also favors the model in the comparison with the hub ensembles, which
  were made in real time.
- **Reporting changes** can shift counts without any change in disease activity.

## What this project does not show

These forecasts show short-horizon accuracy on past data. They do not show that the model would have helped anyone
make a decision, and they are not medical or epidemiological advice.
