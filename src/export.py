"""Tables for the Tableau dashboard (dashboard/tables/). Long format, one fact per row, with the state name and HHS
region on every row, so each table works on its own in Tableau without joins."""

from pathlib import Path

import pandas as pd

from src.states import states_table

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "dashboard" / "tables"
HISTORY_WEEKS = 26  # weeks of actuals shown before the forecast on the timeline

PREDICTION_COLUMNS = ["season", "virus", "jurisdiction", "origin_week", "target_week", "horizon", "refit_week",
                      "actual", "forecast", "lo80", "hi80", "lo95", "hi95", "b1", "b2"]
VIRUS_NAMES = {"covid": "COVID-19", "flu": "Influenza", "rsv": "RSV"}


def with_states(table: pd.DataFrame, states: pd.DataFrame) -> pd.DataFrame:
    """Add state_name, hhs_region and a readable virus name."""
    out = table.merge(states, on="jurisdiction", how="inner")
    if "virus" in out:
        out["virus_name"] = out["virus"].map(VIRUS_NAMES)
    return out


def timeline(actuals: pd.DataFrame, latest: pd.DataFrame) -> pd.DataFrame:
    """Recent weekly actuals followed by the next 4 weeks of forecasts, on one time axis per state and virus."""
    last = latest["origin_week"].max()
    recent = actuals[(actuals["week"] > last - pd.Timedelta(weeks=HISTORY_WEEKS)) & ~actuals["in_reporting_gap"]]
    hist = recent.rename(columns={"admissions": "value"}).assign(kind="actual", horizon=0)
    fc = latest.rename(columns={"target_week": "week", "forecast": "value"}).assign(kind="forecast")
    cols = ["jurisdiction", "virus", "week", "kind", "horizon", "value", "lo80", "hi80", "lo95", "hi95"]
    return pd.concat([hist.reindex(columns=cols), fc.reindex(columns=cols)], ignore_index=True)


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
        "actuals.csv": with_states(actuals, states).sort_values(["virus", "jurisdiction", "week"]),
        "predictions.csv": with_states(predictions[PREDICTION_COLUMNS], states).sort_values(
            ["season", "virus", "horizon", "jurisdiction", "origin_week"]),
        "scores.csv": scores.assign(virus_name=scores["virus"].map(VIRUS_NAMES)),
        "forecast_next4.csv": with_states(latest, states).sort_values(["virus", "jurisdiction", "horizon"]),
        "timeline.csv": with_states(timeline(actuals, latest), states).sort_values(
            ["virus", "jurisdiction", "week", "kind"]),
    }
    paths = []
    for name, table in tables.items():
        path = out_dir / name
        table.to_csv(path, index=False)
        paths.append(path)
    return paths
