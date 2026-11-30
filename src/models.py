"""Pooled LightGBM quantile models across the 50 states and DC, one set per horizon."""

import lightgbm as lgb
import numpy as np
import pandas as pd

from src.backtest import state_codes
from src.features import add_features, add_target

FEATURES = ["y_now", "lag1", "lag2", "lag3", "lag4", "lag52", "mean4", "growth4", "week_of_year", "state"]
QUANTILES = (0.025, 0.1, 0.5, 0.9, 0.975)
INTERVALS = {80: (0.1, 0.9), 95: (0.025, 0.975)}  # interval level -> (lower, upper) quantile
MEDIAN = 0.5

# A pooled model needs most states in its training data, or its forecasts are not comparable
MIN_TRAIN_ROWS = 500
MIN_TRAIN_STATES = 40


def build_pool(df: pd.DataFrame, target: str, horizon: int) -> pd.DataFrame:
    states = state_codes(df)
    d = add_features(df[df["jurisdiction"].isin(states)], target)
    d = add_target(d, horizon)
    d["state"] = pd.Categorical(d["jurisdiction"], categories=states)
    return d


def enough_history(train: pd.DataFrame) -> bool:
    return len(train) >= MIN_TRAIN_ROWS and train["jurisdiction"].nunique() >= MIN_TRAIN_STATES


def fit_quantile_models(train: pd.DataFrame, horizon: int, quantiles=QUANTILES) -> dict:
    X = train[FEATURES]
    y = train[f"target_h{horizon}"]
    models = {}
    for q in quantiles:
        m = lgb.LGBMRegressor(
            objective="quantile", alpha=q, n_estimators=300,
            learning_rate=0.05, num_leaves=31, verbose=-1,
        )
        m.fit(X, y)
        models[q] = m
    return models


def predict_quantiles(models: dict, X: pd.DataFrame) -> pd.DataFrame:
    """One column per quantile (log scale). Each row is sorted so quantiles never cross:
    separately trained quantile models can otherwise put the 10th percentile above the median."""
    qs = sorted(models)
    raw = np.column_stack([models[q].predict(X) for q in qs])
    return pd.DataFrame(np.sort(raw, axis=1), columns=[f"q{q}" for q in qs], index=X.index)
