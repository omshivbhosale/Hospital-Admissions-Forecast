# Hospital Admissions Forecasting (COVID-19, Influenza, RSV)

[![tests](https://github.com/omshivbhosale/Hospital-Admissions-Forecast/actions/workflows/tests.yml/badge.svg)](https://github.com/omshivbhosale/Hospital-Admissions-Forecast/actions/workflows/tests.yml)
[![weekly forecast](https://github.com/omshivbhosale/Hospital-Admissions-Forecast/actions/workflows/weekly.yml/badge.svg)](https://github.com/omshivbhosale/Hospital-Admissions-Forecast/actions/workflows/weekly.yml)

Forecasts weekly new hospital admissions for COVID-19, influenza and RSV 1–4 weeks ahead for the 50 US states
and DC, with 80% and 95% prediction intervals, from CDC's NHSN Weekly Hospital Respiratory Data. Built for a
hospital capacity-planning dashboard in Tableau.

**Interactive dashboard:** [Hospital Admissions Forecast on Tableau Public](https://public.tableau.com/app/profile/omkar.bhosale6092/viz/HospitalAdmissionsForecast/1Next4weeks)

**Live track record:** every Friday, after CDC updates its data, a [GitHub Action](.github/workflows/weekly.yml) saves the next 4 weeks of
forecasts and scores the earlier ones against what CDC reported. Results so far: [LIVE.md](LIVE.md).

**Result:** on the 2025–26 test season, a pooled LightGBM quantile model beat carrying the last reported value
forward for all three viruses at 1–3 weeks ahead (influenza MAE 29.7 vs 40.2 at 1 week, winning in every state).
Further ahead, the advantage holds for influenza (26–27% lower error at every horizon from 1 to 4 weeks) and
grows for RSV (13% lower at 1 week, 33% at 4), but fades for COVID-19 (17% at 1 week, 8% at 4 weeks, where it is
no longer clear of chance). Against the CDC's own ensemble forecasts (FluSight for influenza, the COVID-19 and RSV
Forecast Hubs), it is in the same range on the weighted interval score (WIS) for influenza and COVID-19, clearly
better for COVID-19 at 1 week, and worse for RSV because its RSV intervals are too wide. On the 2024–25
validation season only influenza held up against the simple baseline, so that gain is established for influenza
and still open for COVID-19 and RSV. Full results, including where it failed: [RESULTS.md](RESULTS.md).

## Test season at a glance (50 states + DC, MAE in admissions per state-week)

| Virus | 1 week: model / last value | 2 weeks | 3 weeks | 4 weeks | 80% interval coverage |
|---|---|---|---|---|---|
| COVID-19 | 10.8 / 13.1 | 14.8 / 19.6 | 20.7 / 26.2 | 29.8 / 32.4 | 0.76–0.80 |
| Influenza | 29.7 / 40.2 | 51.3 / 69.4 | 67.4 / 92.4 | 80.3 / 109.9 | 0.84–0.89 |
| RSV | 9.0 / 10.3 | 12.2 / 15.6 | 14.8 / 20.9 | 17.5 / 26.2 | 0.91–0.97 |

## Against the CDC forecast hubs (test season)

Model WIS divided by the hub ensemble's WIS on the same state-weeks; below 1 means this model scored better.
\* marks a difference whose 95% bootstrap interval excludes zero.

| Virus (benchmark) | 1 week | 2 weeks | 3 weeks | 4 weeks |
|---|---|---|---|---|
| COVID-19 (COVID-19 Forecast Hub ensemble) | 0.87* | 0.92 | 0.96 | 1.03 |
| Influenza (FluSight ensemble) | 0.94 | 0.90 | 0.89 | 0.94 |
| RSV (RSV Forecast Hub ensemble) | 1.02 | 1.17* | 1.23* | 1.51* |

The ensembles forecast in real time from data as first reported, while these backtests use revised data, which
favors this model; read near-ties as "in the same range". RSV medians beat the ensemble at every horizon, but the
intervals are too wide, which costs it on WIS.

**Why the COVID-19 and RSV intervals miss:** calibration is already per virus and horizon, with each interval
offset learned on the previous season. Seasons differ: validation was a much harder RSV season than test, so the
RSV offsets were 3–4 times larger than test needed (80% coverage 0.91–0.97). Test was slightly harder than
validation for COVID-19, so its offsets were a little small (0.76–0.80). Details and the fix left for the live
log: [RESULTS.md](RESULTS.md#why-the-covid-19-and-rsv-intervals-miss-their-targets).

## Dashboard

Workbook file: [dashboard/hospital_admissions_forecast.twbx](dashboard/hospital_admissions_forecast.twbx)
(opens in the free Tableau Public desktop app). Four pages: the next 4 weeks for one state, which states are
expected to rise, backtest accuracy against the last-value baseline, and a backtest for one state.

![Next 4 weeks](dashboard/screenshots/1_next_4_weeks.png)

| Which states are rising | Can you trust it |
|---|---|
| ![States rising](dashboard/screenshots/2_states_rising.png) | ![Accuracy](dashboard/screenshots/3_can_you_trust_it.png) |

![Backtest for one state](dashboard/screenshots/4_backtest_one_state.png)

## How it works

```mermaid
flowchart LR
    A[CDC NHSN data<br/>weekly, 2020 on] --> B[Download<br/>dated snapshot]
    B --> C[Clean<br/>one row per state-week<br/>2024 gap flagged]
    C --> D[Rolling backtest<br/>refit every 4 weeks<br/>on reported weeks only]
    D --> E[Calibrate intervals<br/>on the previous season]
    E --> F[Score vs baselines and<br/>CDC hub ensembles<br/>MAE, WIS, coverage, bootstrap CI]
    E --> G[Live forecasts<br/>logged before CDC reports the weeks]
    F --> H[Tableau dashboard tables]
    G --> H
```

- **Model:** LightGBM quantile regression pooled across states, one set per horizon; lags, rolling mean,
  growth, week of year and state as features, on log counts.
- **No look-ahead:** every forecast comes from a model trained only on weeks reported before its origin, and a
  test enforces it.
- **Honest evaluation:** modeling choices on the 2024–25 season, final scores on 2025–26, intervals for each
  season calibrated on the season before. Forecasts from November 2026 onwards are logged before CDC reports the
  target weeks, and scored once it does (`forecasts/log/`, [LIVE.md](LIVE.md)).
- **2024 reporting gap:** May–October 2024 had voluntary reporting, so those weeks are masked and never scored.

## Project structure

```
src/
  data.py       download from data.cdc.gov
  clean.py      one row per jurisdiction and week, 2024 gap flag
  features.py   lags, rolling mean, growth (past values only)
  models.py     pooled LightGBM quantile models
  rolling.py    rolling-origin backtest with refits
  calibrate.py  conformalized quantile regression offsets
  evaluate.py   MAE, coverage, interval score, WIS, bootstrap CI, states won
  hubs.py       CDC forecast hub ensembles: download, align, compare
  forecast.py   live forecasts and the forecast log
  weekly.py     the weekly live run (GitHub Actions)
  export.py     Tableau dashboard tables
  run.py        the whole pipeline
scripts/run_pipeline.py
tests/          pytest, synthetic data only
notebooks/
  01_data_exploration.ipynb
  02_results.ipynb
reports/        every number in this README and RESULTS.md, as JSON
forecasts/log/  forecasts saved before CDC reported their target weeks
LIVE.md         live scores and the newest forecast, written by the weekly run
dashboard/      Tableau workbook (.twbx), its tables, screenshots
```

## Run it

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q

python -m scripts.run_pipeline --final    # download, backtests, scores, live forecasts, dashboard tables
```

A full run takes about 30 minutes on a laptop (about 2,000 small models). The weekly run
(`python -m src.weekly`) takes under a minute: it only makes the new forecasts and scores the earlier ones.

## Data

[Weekly Hospital Respiratory Data (HRD) Metrics by Jurisdiction, NHSN](https://data.cdc.gov/Public-Health-Surveillance/Weekly-Hospital-Respiratory-Data-HRD-Metrics-by-Ju/ua7e-t2fy),
CDC, U.S. Government Works.

Benchmark forecasts: the ensemble model outputs of the [FluSight](https://github.com/cdcepi/FluSight-forecast-hub),
[COVID-19](https://github.com/CDCgov/covid19-forecast-hub) and [RSV](https://github.com/CDCgov/rsv-forecast-hub)
forecast hubs, downloaded by `src/hubs.py` into `data/hubs/`.

This is a portfolio project, not a clinical or public-health tool.

## License

The code is under the [MIT License](LICENSE).
