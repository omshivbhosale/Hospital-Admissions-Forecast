"""Tables for the Power BI dashboard (dashboard/tables/). Long format, one fact per row, so Power BI can
relate them through `states.csv` and slice by virus, horizon and season."""

from pathlib import Path

import pandas as pd

from src.states import states_table

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "dashboard" / "tables"

PREDICTION_COLUMNS = ["season", "virus", "jurisdiction", "origin_week", "target_week", "horizon", "refit_week",
                      "actual", "forecast", "lo80", "hi80", "lo95", "hi95", "b1", "b2"]


def export_tables(df: pd.DataFrame, predictions: pd.DataFrame, scores: pd.DataFrame, latest: pd.DataFrame,
                  out_dir: Path = TABLES) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    states = states_table()
    actuals = df[df["jurisdiction"].isin(states["jurisdiction"])].melt(
        id_vars=["jurisdiction", "week", "in_reporting_gap", "pct_hospitals_reporting"],
        value_vars=["covid", "flu", "rsv"], var_name="virus", value_name="admissions",
    )
    tables = {
        "states.csv": states,
        "actuals.csv": actuals.sort_values(["virus", "jurisdiction", "week"]),
        "predictions.csv": predictions[PREDICTION_COLUMNS].sort_values(
            ["season", "virus", "horizon", "jurisdiction", "origin_week"]),
        "scores.csv": scores,
        "forecast_next4.csv": latest.sort_values(["virus", "jurisdiction", "horizon"]),
    }
    paths = []
    for name, table in tables.items():
        path = out_dir / name
        table.to_csv(path, index=False)
        paths.append(path)
    return paths
