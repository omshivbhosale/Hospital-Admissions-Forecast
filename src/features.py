"""Features for the pooled LightGBM model. Every feature at week t uses only values up to and including t."""

import numpy as np
import pandas as pd

LAGS = (1, 2, 3, 4, 52)


def add_features(df: pd.DataFrame, target: str) -> pd.DataFrame:
    d = df.sort_values(["jurisdiction", "week"]).copy()
    # Gap weeks are masked to missing, so the model never learns from the partial-reporting window
    y = np.log1p(d[target]).mask(d["in_reporting_gap"])
    g = y.groupby(d["jurisdiction"])
    d["y_now"] = y
    for lag in LAGS:
        d[f"lag{lag}"] = g.shift(lag)
    d["mean4"] = g.transform(lambda s: s.rolling(4).mean())
    d["growth4"] = d["y_now"] - d["lag4"]
    d["week_of_year"] = d["week"].dt.isocalendar().week.astype(int)
    return d


def add_target(d: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Attach the log value h weeks after each origin. Missing if that week is in the gap."""
    d = d.copy()
    d[f"target_h{horizon}"] = d.groupby("jurisdiction")["y_now"].shift(-horizon)
    return d