"""Conformalized quantile regression (CQR) for the 80% and 95% intervals.

Each season's intervals are widened or narrowed by an offset estimated on the season before it, from
forecasts made by the same rolling procedure. The offset therefore reflects the errors of the same kind
of model it is applied to. The season being scored is never used to set its own offset.
"""

import numpy as np
import pandas as pd

from src.models import INTERVALS, MEDIAN

MIN_CAL_ROWS = 500
MIN_CAL_STATES = 40


def cqr_offset(y: np.ndarray, lo: np.ndarray, hi: np.ndarray, level: float = 0.8) -> float:
    """How far to move both interval edges so that `level` of calibration points fall inside."""
    scores = np.maximum(lo - y, y - hi)  # negative when a point is well inside its interval
    n = len(scores)
    q_level = min(1.0, np.ceil((n + 1) * level) / n)
    return float(np.quantile(scores, q_level))


def season_offsets(cal: pd.DataFrame) -> dict:
    """Offset per interval level from one virus and horizon's calibration-season forecasts.

    Returns {80: offset or None, 95: offset or None, "n": rows}. None means too few calibration
    forecasts, and the raw (uncalibrated) interval is used instead.
    """
    n = len(cal)
    if n < MIN_CAL_ROWS or cal["jurisdiction"].nunique() < MIN_CAL_STATES:
        return {80: None, 95: None, "n": n}
    out = {"n": n}
    for level, (lo_q, hi_q) in INTERVALS.items():
        out[level] = cqr_offset(cal["y"].to_numpy(), cal[f"q{lo_q}"].to_numpy(), cal[f"q{hi_q}"].to_numpy(), level / 100)
    return out


def apply_offsets(preds: pd.DataFrame, offsets: dict) -> pd.DataFrame:
    """Add forecast, intervals and baselines in admissions (not log), calibrated where an offset exists.

    The median always stays inside its interval, even when an offset narrows the interval.
    """
    p = preds.copy()
    med = p[f"q{MEDIAN}"]
    for level, (lo_q, hi_q) in INTERVALS.items():
        off = offsets.get(level)
        lo, hi = p[f"q{lo_q}"], p[f"q{hi_q}"]
        if off is not None:
            lo, hi = np.minimum(lo - off, med), np.maximum(hi + off, med)
        p[f"lo{level}"] = np.clip(np.expm1(lo), 0, None)
        p[f"hi{level}"] = np.clip(np.expm1(hi), 0, None)
        p[f"calibrated{level}"] = off is not None
    p["actual"] = np.expm1(p["y"])
    p["forecast"] = np.clip(np.expm1(med), 0, None)
    p["b1"] = np.expm1(p["y_now"])
    p["b2"] = np.expm1(p["y_ref"])
    return p
