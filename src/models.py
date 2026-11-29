"""Pooled LightGBM quantile model across the 51 states and DC."""

import lightgbm as lgb
import numpy as np
import pandas as pd

from src.backtest import VALIDATION, state_codes
from src.features import add_features, add_target

FEATURES = ["y_now", "lag1", "lag2", "lag3", "lag4", "lag52", "mean4", "growth4", "week_of_year", "state"]
QUANTILES = (0.1, 0.5, 0.9)  # 0.1 and 0.9 give the 80% interval; 0.5 is the median forecast


def build_pool(df: pd.DataFrame, target: str, horizon: int) -> pd.DataFrame:
    states = state_codes(df)
    d = add_features(df[df["jurisdiction"].isin(states)], target)
    d = add_target(d, horizon)
    d["state"] = pd.Categorical(d["jurisdiction"], categories=states)
    return d


def fit_quantile_models(train: pd.DataFrame, horizon: int) -> dict:
    X = train[FEATURES]
    y = train[f"target_h{horizon}"]
    models = {}
    for q in QUANTILES:
        m = lgb.LGBMRegressor(
            objective="quantile", alpha=q, n_estimators=300,
            learning_rate=0.05, num_leaves=31, verbose=-1,
        )
        m.fit(X, y)
        models[q] = m
    return models


def run_horizon(d: pd.DataFrame, horizon: int) -> dict:
    tgt = f"target_h{horizon}"
    target_week = d["week"] + pd.Timedelta(weeks=horizon)
    train = d[target_week < VALIDATION[0]].dropna(subset=[tgt])
    val = d[target_week.between(*VALIDATION)].dropna(subset=[tgt, "y_now"])

    models = fit_quantile_models(train, horizon)
    lo, med, hi = (models[q].predict(val[FEATURES]) for q in QUANTILES)

    actual = np.expm1(val[tgt])
    model_mae = (actual - np.expm1(med)).abs().mean()
    b1_mae = (actual - np.expm1(val["y_now"])).abs().mean()
    coverage80 = ((actual >= np.expm1(lo)) & (actual <= np.expm1(hi))).mean()
    return {"horizon": horizon, "model_mae": round(model_mae, 1), "b1_mae": round(b1_mae, 1),
            "coverage80": round(coverage80, 3), "n": len(val)}


def run_all(df: pd.DataFrame, target: str) -> pd.DataFrame:
    results = []
    for h in (1, 2, 3, 4):
        results.append(run_horizon(build_pool(df, target, h), h))
    return pd.DataFrame(results)