"""Week-by-week validation predictions for the dashboard, with CQR-calibrated 80% intervals."""

import numpy as np
import pandas as pd

from src.backtest import VALIDATION
from src.calibrate import CAL_END, CAL_START, MIN_ROWS, MIN_STATES, cqr_offset
from src.models import FEATURES, build_pool, fit_quantile_models


def calibration_offset(df: pd.DataFrame, target: str, horizon: int):
    """CQR offset from the Nov 2023 to Apr 2024 window, or None if there is not enough history."""
    d = build_pool(df, target, horizon)
    tgt = f"target_h{horizon}"
    tw = d["week"] + pd.Timedelta(weeks=horizon)

    cal_train = d[tw < CAL_START].dropna(subset=[tgt])
    if cal_train["jurisdiction"].nunique() < MIN_STATES or len(cal_train) < MIN_ROWS:
        return None

    cal = d[tw.between(CAL_START, CAL_END)].dropna(subset=[tgt, "y_now"])
    models = fit_quantile_models(cal_train, horizon)
    lo = models[0.1].predict(cal[FEATURES])
    hi = models[0.9].predict(cal[FEATURES])
    return cqr_offset(cal[tgt].to_numpy(), lo, hi)


def validation_predictions(df: pd.DataFrame, target: str, horizon: int) -> pd.DataFrame:
    d = build_pool(df, target, horizon)
    tgt = f"target_h{horizon}"
    target_week = d["week"] + pd.Timedelta(weeks=horizon)
    train = d[target_week < VALIDATION[0]].dropna(subset=[tgt])
    val = d[target_week.between(*VALIDATION)].dropna(subset=[tgt, "y_now"]).copy()

    models = fit_quantile_models(train, horizon)
    lo_log = models[0.1].predict(val[FEATURES])
    med_log = models[0.5].predict(val[FEATURES])
    hi_log = models[0.9].predict(val[FEATURES])

    offset = calibration_offset(df, target, horizon)
    if offset is None:
        offset = np.nan

    return pd.DataFrame({
        "virus": target,
        "jurisdiction": val["jurisdiction"].values,
        "origin_week": val["week"].values,
        "target_week": (val["week"] + pd.Timedelta(weeks=horizon)).values,
        "horizon": horizon,
        "actual": np.expm1(val[tgt].values),
        "forecast": np.clip(np.expm1(med_log), 0, None),
        "lo80": np.clip(np.expm1(lo_log - offset), 0, None),
        "hi80": np.clip(np.expm1(hi_log + offset), 0, None),
        "lo80_raw": np.clip(np.expm1(lo_log), 0, None),
        "hi80_raw": np.clip(np.expm1(hi_log), 0, None),
    })


def export_validation(df: pd.DataFrame, path: str = "dashboard/tables/validation_predictions.csv") -> pd.DataFrame:
    frames = [
        validation_predictions(df, target, h)
        for target in ("covid", "flu")  # RSV left out: not forecast-validated (see RESULTS.md)
        for h in (1, 2, 3, 4)
    ]
    out = pd.concat(frames, ignore_index=True)
    out.to_csv(path, index=False)
    return out