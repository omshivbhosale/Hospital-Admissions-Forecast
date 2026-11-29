"""Final, one-time scoring on the test season. Run once, after the configuration is locked."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.backtest import HORIZONS, TEST, baseline_errors, state_codes
from src.calibrate import CAL_END, CAL_START, MIN_ROWS, MIN_STATES, _predict, cqr_offset
from src.models import build_pool, fit_quantile_models


def score_test_season(df, target, horizon):
    d = build_pool(df, target, horizon)
    tgt = f"target_h{horizon}"
    tw = d["week"] + pd.Timedelta(weeks=horizon)

    # The offset is estimated from the calibration window, exactly as before
    cal_train = d[tw < CAL_START].dropna(subset=[tgt])
    if cal_train["jurisdiction"].nunique() < MIN_STATES or len(cal_train) < MIN_ROWS:
        return {"horizon": horizon, "note": "not enough history before the calibration window"}
    cal = d[tw.between(CAL_START, CAL_END)].dropna(subset=[tgt, "y_now"])
    y, lo, _, hi = _predict(fit_quantile_models(cal_train, horizon), cal, tgt)
    offset = cqr_offset(y, lo, hi)

    # The final model trains on every target before the test season
    train = d[tw < TEST[0]].dropna(subset=[tgt])
    test = d[tw.between(*TEST)].dropna(subset=[tgt, "y_now"])
    _, lo, med, hi = _predict(fit_quantile_models(train, horizon), test, tgt)

    preds = pd.DataFrame({
        "jurisdiction": test["jurisdiction"].to_numpy(),
        "week": test["week"].to_numpy(),
        "model": np.expm1(med),
        "lo": np.expm1(lo - offset),
        "hi": np.expm1(hi + offset),
    })

    # Baselines on exactly the same rows as the model
    base = baseline_errors(df, target).reset_index()
    base = base[
        (base["horizon"] == horizon)
        & base["jurisdiction"].isin(state_codes(df))
        & base["target"].between(*TEST)
    ]
    m = preds.merge(base[["jurisdiction", "week", "actual", "b1", "b2"]], on=["jurisdiction", "week"])

    return {
        "horizon": horizon,
        "n": len(m),
        "model_mae": round(float((m["actual"] - m["model"]).abs().mean()), 1),
        "b1_mae": round(float((m["actual"] - m["b1"]).abs().mean()), 1),
        "b2_mae": round(float((m["actual"] - m["b2"]).abs().mean()), 1),
        "coverage80": round(float(((m["actual"] >= m["lo"]) & (m["actual"] <= m["hi"])).mean()), 3),
        "offset_log": round(offset, 3),
    }


def run_test_season(df, path="reports/test_scores.json"):
    report = {
        "test_window": [str(TEST[0].date()), str(TEST[1].date())],
        "pool": "50 states and DC",
        "note": "scored once, after the configuration was locked on validation",
    }
    for target in ["covid", "flu", "rsv"]:
        report[target] = [score_test_season(df, target, h) for h in HORIZONS]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(report, indent=2))
    return report