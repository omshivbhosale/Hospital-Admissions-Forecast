# Live track record

Forecasts saved before CDC reported the target week, then scored once it did. A saved forecast is never
changed: each file in [forecasts/log/](forecasts/log) is one week's forecasts, and its commit shows when it was made.

Updated 2026-12-18. Newest reported week: 2026-12-12. Forecast rounds saved: 2. Forecasts scored so far: 612.

## Scores so far (50 states + DC)

| Virus | Weeks ahead | Forecasts | Target weeks | Model MAE | Last-value MAE | 80% interval coverage | 95% interval coverage |
|---|---|---|---|---|---|---|---|
| COVID-19 | 1 | 51 | 1 | 16.3 | 19.9 | 0.84 | 0.96 |
| COVID-19 | 2 | 51 | 1 | 22.7 | 39.9 | 0.76 | 0.94 |
| COVID-19 | 3 | 51 | 1 | 51.7 | 81.0 | 0.65 | 0.88 |
| COVID-19 | 4 | 51 | 1 | 47.7 | 85.4 | 0.86 | 1.00 |
| Influenza | 1 | 51 | 1 | 39.8 | 72.2 | 0.90 | 0.96 |
| Influenza | 2 | 51 | 1 | 86.9 | 154.0 | 0.86 | 0.94 |
| Influenza | 3 | 51 | 1 | 143.0 | 236.4 | 0.90 | 0.98 |
| Influenza | 4 | 51 | 1 | 101.9 | 176.2 | 0.96 | 1.00 |
| RSV | 1 | 51 | 1 | 6.1 | 8.4 | 0.86 | 0.96 |
| RSV | 2 | 51 | 1 | 8.1 | 15.5 | 0.86 | 0.92 |
| RSV | 3 | 51 | 1 | 9.6 | 25.2 | 0.88 | 0.96 |
| RSV | 4 | 51 | 1 | 14.3 | 33.2 | 0.86 | 0.98 |

With only a few target weeks these numbers move a lot from week to week: states in the same week share the same epidemic.

## Newest forecast, from data through 2026-12-12

Sum of the state medians, admissions per week.

| Virus | Last reported week | 2026-12-19 | 2026-12-26 | 2027-01-02 | 2027-01-09 |
|---|---|---|---|---|---|
| COVID-19 | 9,223 | 10,545 | 13,115 | 14,195 | 13,813 |
| Influenza | 20,387 | 23,342 | 25,574 | 23,055 | 14,814 |
| RSV | 3,196 | 3,916 | 4,818 | 5,717 | 6,017 |
