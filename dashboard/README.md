# Tableau dashboard

Published: [Tableau Public](https://public.tableau.com/app/profile/omkar.bhosale6092/viz/HospitalAdmissionsForecast/1Next4weeks). Workbook: `hospital_admissions_forecast.twbx` (data extracts packaged inside). Screenshots are in `screenshots/`.
To refresh it after a new pipeline run, open the workbook, use Data > Refresh All Extracts with the new
`tables/`, then File > Export Packaged Workbook.

Built in Tableau Desktop Public Edition (free, Mac and Windows). The pipeline writes every table to
`dashboard/tables/`; each one has `state_name`, `hhs_region` and `virus_name` on every row, so no joins are needed.
Menu names below may differ slightly between Tableau versions.

## Tables

| Table | One row per | Use it for |
|---|---|---|
| `timeline.csv` | state, virus, week | Page 1: last 26 weeks of actuals (`kind = actual`) followed by 4 forecast weeks (`kind = forecast`) |
| `forecast_next4.csv` | state, virus, horizon | Page 2: change expected in the next 2 weeks |
| `scores.csv` | season, virus, horizon, slice | Page 3: accuracy against the baselines, interval coverage |
| `predictions.csv` | season, state, virus, horizon, week | Page 4: backtest, actual vs forecast for one state |
| `actuals.csv` | state, virus, week | Full history, if you want a longer view |

Connect each table as its own data source (Data > New Data Source > Text file). Set every `week` and `*_week`
field to type Date, and give `state_name` the geographic role State/Province.

## Page 1: Next 4 weeks (`timeline.csv`)

- Columns: `week` (exact date, continuous). Rows: Measure Values, filtered to `value`, `lo80`, `hi80`, `lo95`, `hi95`.
- Color by Measure Names: `value` dark; the 80% bounds medium; the 95% bounds light or dashed.
- Filters (shown as single-value dropdowns): `state_name`, `virus_name`.
- A text box sheet for the headline: filter `kind = forecast` and `horizon = 2`, show `value` with `lo80` to `hi80`.

## Page 2: Which states are rising (`forecast_next4.csv`)

- Calculated field **Change in 2 weeks**: `(SUM([forecast]) - SUM([last_value])) / SUM([last_value])`, formatted as a percentage.
- Filter `horizon = 2` and a `virus_name` filter. Sorted bar chart of Change in 2 weeks by state (a map is an
  optional addition; small states are hard to see on one).

## Page 3: Can you trust it (`scores.csv`)

- Filter `slice = states`; filters for `season` and `virus_name`.
- Bars: `horizon` on Columns, Measure Values (`model_mae`, `b1_mae`) side by side. Title: "Forecast error vs
  carrying the last value forward".
- Lines: `coverage80` and `coverage95` by `horizon`, with constant reference lines at 0.80 and 0.95.
- A text box: these are backtests on past seasons; the model's advantage is established for influenza only (see RESULTS.md).

## Page 4: Backtest for one state (`predictions.csv`)

- Filters: `state_name`, `virus_name`, `season` (default test), `horizon` (default 2).
- Columns: `target_week`. Rows: Measure Values `actual`, `forecast`, `lo80`, `hi80`.

Add a footer on every page: portfolio project using CDC NHSN data, not guidance for real capacity decisions.

## Save and share

- **File > Save As** a packaged workbook (`.twbx`) into `dashboard/` so it is in the repo.
- **Save to Tableau Public** for a public link to put in the README and on your resume.
- Export each page as an image (or take screenshots) into `dashboard/screenshots/` for the README.
