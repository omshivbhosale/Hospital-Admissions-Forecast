# Results: Weekly Hospital Admissions Forecasting (COVID-19, Influenza, RSV)

This document reports what the forecasting pipeline achieved, including where it failed. It is a portfolio project, not a clinical or public-health tool. Do not use these forecasts for staffing or patient-care decisions.

## Data and scope

- Source: CDC NHSN Weekly Hospital Respiratory Data, pulled from the Socrata API (dataset `ua7e-t2fy`).
- Series: weekly new hospital admissions for COVID-19, influenza and RSV.
- Geography: 51 states and DC form the modeling pool. Territories (AS, GU, MP, PR, VI), the national total (USA) and HHS Regions 1 to 10 are excluded from the pool and reported separately, if at all.
- Horizons: 1 to 4 weeks ahead.
- Reporting gap: May 1 to October 31, 2024 is flagged `in_reporting_gap` and excluded from training and scoring. Reporting rates in that window were much lower (about 35% of hospitals versus about 94% in comparable weeks), so the counts are not comparable. See "The 2024 reporting gap" below.

## Splits

| Split | Window | Use |
|---|---|---|
| Calibration | 2023-11-01 to 2024-04-30 | Interval calibration offset only |
| Validation | 2024-11-01 to 2025-10-31 | Model comparison and development choices |
| Test | 2025-11-01 to 2026-10-31 | One-time final scoring |

The test season was scored once, with the configuration fixed beforehand. No test results were used to change the model.

## Baselines

- **B1, last value carried forward:** the forecast for week t+h is the last observed value.
- **B2, same week last season:** the forecast is the value 52 weeks before the target week.

On validation, B1 was the stronger baseline for COVID-19 at every horizon and for RSV at every horizon. For influenza, B1 won at horizons 1 and 2, the two were tied at horizon 3, and B2 won at horizon 4. Full per-state numbers are in `reports/backtest_baselines.json`.

## Model

- **Pooled LightGBM quantile regression.** One model per horizon, trained across all states, with state as a categorical feature.
- **Features:** current value, lags 1, 2, 3, 4 and 52 weeks, 4-week mean, 4-week growth, week of year, and state. Values are log1p-transformed.
- **Quantiles:** 0.1, 0.5 and 0.9. The 0.5 quantile is the point forecast; the 0.1 and 0.9 quantiles form the 80% interval.
- **Classical comparison:** Holt-Winters exponential smoothing (statsmodels), fitted on log counts with a 52-week season. It was checked only on Michigan COVID-19 in validation and was not scored on the test season.

## Validation results (states, MAE in admissions)

The pooled LightGBM model lost to B1 on COVID-19 at every horizon. For example, at horizon 1 it scored 27.2 against B1's 25.8, and at horizon 4 it scored 109.2 against B1's 62.0. On influenza, it beat B1 at horizons 2 to 4. On RSV, it was much worse than the baselines.

Before interval calibration, the 80% intervals covered only about 49 to 69% of outcomes, so they were too narrow.

## Interval calibration: what was tried

Calibration was chosen by looking at validation coverage, which is a process weakness. Only the test season gives a clean check on the final choice.

1. **Multiplicative width scaling.** Rejected. For RSV, the fitted scale factor was about 1.8 billion, because the training set was too small. This led to a minimum-data guard.
2. **Additive margin.** Rejected. It shrank the COVID-19 intervals and did not fix the coverage gap.
3. **Conformalized quantile regression (CQR).** Chosen. It takes the finite-sample quantile at level ceil((n+1)·0.8)/n of the calibration nonconformity scores and widens or narrows each interval by that offset.
   - On validation, calibrated COVID-19 coverage was about 0.65 to 0.72, up from 0.51 to 0.69 uncalibrated.
   - Influenza became over-covered, at about 0.89 to 0.92, up from about 0.49 to 0.67.
   - RSV was not calibrated. The guard stopped it because the calibration set was too small.

## Test season results (50 states and DC, n = 2,703 per horizon)

| Virus | Horizon | Model MAE | B1 MAE | B2 MAE | 80% coverage |
|---|---|---|---|---|---|
| COVID-19 | 1 | 11.0 | 13.1 | 86.1 | 0.68 |
| COVID-19 | 2 | 15.0 | 19.6 | 86.1 | 0.66 |
| COVID-19 | 3 | 20.8 | 26.2 | 86.1 | 0.65 |
| COVID-19 | 4 | 28.2 | 32.4 | 86.1 | 0.61 |
| Influenza | 1 | 31.6 | 40.2 | 132.0 | 0.92 |
| Influenza | 2 | 54.1 | 69.4 | 132.0 | 0.93 |
| Influenza | 3 | 70.9 | 92.4 | 132.0 | 0.96 |
| Influenza | 4 | 85.3 | 109.9 | 132.0 | 0.96 |

RSV was not scored on the test season.

**Reading the test results:**

- The model beat both baselines at every horizon for COVID-19 and influenza. This reverses the validation result for COVID-19, where B1 won.
- COVID-19 intervals were too narrow on test (0.61 to 0.68 against a target of 0.80).
- Influenza intervals were too wide on test (0.92 to 0.96 against a target of 0.80). That is conservative, but it is still miscalibrated.
- Each evaluation covers one winter season. Neither season is a stable verdict on its own, so the model's advantage over B1 is not yet established across seasons.

## The 2024 reporting gap

May to October 2024 has low reporting completeness. Its counts are not comparable with other periods, so the window was:

- flagged, with a boolean `in_reporting_gap` column,
- excluded from training and scoring,
- masked to missing for the feature calculations,
- interpolated only for fitting the classical model.

Excluding the window is a judgment call. Including it would bias the lag and mean features and the training targets.

## Limitations

- **Michigan is not reported separately** on the test season. The roadmap's Michigan focus would require another look at the test data, so it is left out of the final numbers.
- **RSV is not forecast-validated.** Its history is short, most jurisdictions start reporting in December 2023, and a few start in September or October 2024. Point forecasts were much worse than the baselines in validation, and no intervals were calibrated or scored.
- **The classical model was not compared on the test season.** Its only evaluation was on Michigan COVID-19 in validation.
- **Interval methods were selected using validation coverage.** The test season is the only clean check.
- **Two seasons at most.** Results may change with more winters of data.
- **Data revisions.** NHSN values can be revised after first publication. The pipeline uses the data as pulled and does not track revisions.
- **Reporting changes.** Changes in which hospitals report can shift counts without any change in disease activity.

## What this project does not show

These forecasts show short-horizon accuracy on past data. They do not show that the model would have helped anyone make a decision, and they are not medical or epidemiological advice.
