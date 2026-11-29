"""Forward forecasts from the latest reported week, for the dashboard's 'Next 4 weeks' page."""

import numpy as np
import pandas as pd

from src.export import calibration_offset
from src.models import FEATURES, build_pool, fit_quantile_models


def latest_forecasts(df: pd.DataFrame, target: str, horizon: int) -> pd.DataFrame:
    d = build_pool(df, target, horizon)
    tgt = f"target_h{horizon}"
    origin_week = d["week"].max()

    train = d.dropna(subset=[tgt])  # every row whose target week has already been reported
    origin = d[d["week"] == origin_week].dropna(subset=["y_now"]).copy()

    models = fit_quantile_models(train, horizon)
    lo = models[0.1].predict(origin[FEATURES])
    med = models[0.5].predict(origin[FEATURES])
    hi = models[0.9].predict(origin[FEATURES])

    offset = calibration_offset(df, target, horizon)
    if offset is None:
        offset = np.nan

    return pd.DataFrame({
        "virus": target,
        "jurisdiction": origin["jurisdiction"].values,
        "origin_week": origin_week,
        "target_week": origin_week + pd.Timedelta(weeks=horizon),
        "horizon": horizon,
        "forecast": np.clip(np.expm1(med), 0, None),
        "lo80": np.clip(np.expm1(lo - offset), 0, None),
        "hi80": np.clip(np.expm1(hi + offset), 0, None),
    })


def export_latest(df: pd.DataFrame, path: str = "dashboard/tables/forecast_next4.csv") -> pd.DataFrame:
    frames = [
        latest_forecasts(df, target, h)
        for target in ("covid", "flu")  # RSV left out, as in the validation export
        for h in (1, 2, 3, 4)
    ]
    out = pd.concat(frames, ignore_index=True)
    out.to_csv(path, index=False)
    return out