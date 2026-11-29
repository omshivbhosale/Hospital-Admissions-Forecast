"""Conformalized quantile regression (CQR): shift each interval edge by an offset estimated on a
calibration window that comes before validation. Validation is only used to report, never to choose."""

import numpy as np
import pandas as pd

from src.backtest import VALIDATION
from src.models import FEATURES, QUANTILES, build_pool, fit_quantile_models

CAL_START = pd.Timestamp("2023-11-01")
CAL_END = pd.Timestamp("2024-04-30")
MIN_STATES = 40   # the pooled model needs many states with history before the calibration window
MIN_ROWS = 2000


def cqr_offset(y: np.ndarray, lo: np.ndarray, hi: np.ndarray, level: float = 0.8) -> float:
    """How far to move both interval edges so that `level` of calibration points fall inside."""
    scores = np.maximum(lo - y, y - hi)  # negative when a point is well inside its interval
    n = len(scores)
    q_level = min(1.0, np.ceil((n + 1) * level) / n)
    return float(np.quantile(scores, q_level))


def _predict(models, data, tgt):
    lo, med, hi = (models[q].predict(data[FEATURES]) for q in QUANTILES)
    return data[tgt].to_numpy(), lo, med, hi


def calibrated_coverage(df, target, horizon):
    d = build_pool(df, target, horizon)
    tgt = f"target_h{horizon}"
    tw = d["week"] + pd.Timedelta(weeks=horizon)

    cal_train = d[tw < CAL_START].dropna(subset=[tgt])
    if cal_train["jurisdiction"].nunique() < MIN_STATES or len(cal_train) < MIN_ROWS:
        return {"horizon": horizon, "note": "not enough history before the calibration window"}

    cal = d[tw.between(CAL_START, CAL_END)].dropna(subset=[tgt, "y_now"])
    y, lo, _, hi = _predict(fit_quantile_models(cal_train, horizon), cal, tgt)
    offset = cqr_offset(y, lo, hi)

    val_train = d[tw < VALIDATION[0]].dropna(subset=[tgt])
    val = d[tw.between(*VALIDATION)].dropna(subset=[tgt, "y_now"])
    y, lo, _, hi = _predict(fit_quantile_models(val_train, horizon), val, tgt)
    lo_c, hi_c = lo - offset, hi + offset

    return {
        "horizon": horizon,
        "offset_log": round(offset, 3),
        "raw_coverage80": round(float(((y >= lo) & (y <= hi)).mean()), 3),
        "calibrated_coverage80": round(float(((y >= lo_c) & (y <= hi_c)).mean()), 3),
        "n": len(val),
    }