"""Forward forecasts from the latest reported week, and a log that scores them once the weeks are reported.

The log is the project's cleanest test: every forecast is saved before CDC reports its target week, and
nothing about the model changes after seeing how it did.
"""

from pathlib import Path

import numpy as np
import pandas as pd

from src.backtest import HORIZONS, LIVE_START
from src.calibrate import apply_offsets
from src.models import FEATURES, build_pool, enough_history, fit_quantile_models, predict_quantiles

ROOT = Path(__file__).resolve().parents[1]
LOG_DIR = ROOT / "forecasts" / "log"
LOG_COLUMNS = ["virus", "jurisdiction", "origin_week", "target_week", "horizon",
               "forecast", "lo80", "hi80", "lo95", "hi95", "last_value", "calibrated80", "calibrated95"]


def latest_forecasts(df: pd.DataFrame, target: str, horizon: int, offsets: dict) -> pd.DataFrame:
    """Forecast `horizon` weeks past the last reported week, trained on every target reported so far."""
    d = build_pool(df, target, horizon)
    tgt = f"target_h{horizon}"
    origin_week = d["week"].max()
    tw = d["week"] + pd.Timedelta(weeks=horizon)
    train = d[tw <= origin_week].dropna(subset=[tgt])
    origin = d[d["week"] == origin_week].dropna(subset=["y_now"])
    if origin.empty or not enough_history(train):
        return pd.DataFrame(columns=LOG_COLUMNS)

    q = predict_quantiles(fit_quantile_models(train, horizon), origin[FEATURES])
    p = pd.DataFrame({"y": np.nan, "y_now": origin["y_now"].to_numpy(), "y_ref": np.nan})
    p[q.columns] = q.to_numpy()
    p = apply_offsets(p, offsets)
    return pd.DataFrame({
        "virus": target,
        "jurisdiction": origin["jurisdiction"].to_numpy(),
        "origin_week": origin_week,
        "target_week": origin_week + pd.Timedelta(weeks=horizon),
        "horizon": horizon,
        "forecast": p["forecast"].to_numpy(),
        "lo80": p["lo80"].to_numpy(), "hi80": p["hi80"].to_numpy(),
        "lo95": p["lo95"].to_numpy(), "hi95": p["hi95"].to_numpy(),
        "last_value": p["b1"].to_numpy(),
        "calibrated80": p["calibrated80"].to_numpy(), "calibrated95": p["calibrated95"].to_numpy(),
    })


def all_latest(df: pd.DataFrame, offsets: dict, viruses) -> pd.DataFrame:
    """offsets: {(virus, horizon): {80: ..., 95: ...}}."""
    frames = [latest_forecasts(df, v, h, offsets.get((v, h), {})) for v in viruses for h in HORIZONS]
    return pd.concat([f for f in frames if not f.empty], ignore_index=True)


def log_forecasts(fc: pd.DataFrame, log_dir: Path = LOG_DIR) -> Path:
    """Save this origin's forecasts once. A later run for the same origin never overwrites them,
    so the log always holds what was forecast before the outcome was known."""
    log_dir.mkdir(parents=True, exist_ok=True)
    origin = pd.Timestamp(fc["origin_week"].iloc[0]).date().isoformat()
    path = log_dir / f"forecast_origin_{origin}.csv"
    if not path.exists():
        fc[LOG_COLUMNS].to_csv(path, index=False)
    return path


def score_log(df: pd.DataFrame, log_dir: Path = LOG_DIR) -> dict:
    """Score every logged forecast whose target week (from LIVE_START on) has now been reported."""
    files = sorted(log_dir.glob("forecast_origin_*.csv"))
    if not files:
        return {"logged_origins": 0, "scored_rows": 0, "results": []}
    log = pd.concat([pd.read_csv(f, parse_dates=["origin_week", "target_week"]) for f in files], ignore_index=True)
    actuals = df.melt(id_vars=["jurisdiction", "week", "in_reporting_gap"], value_vars=["covid", "flu", "rsv"],
                      var_name="virus", value_name="actual")
    m = log.merge(actuals, left_on=["virus", "jurisdiction", "target_week"],
                  right_on=["virus", "jurisdiction", "week"], how="inner")
    m = m[(m["target_week"] >= LIVE_START) & m["actual"].notna() & ~m["in_reporting_gap"]]

    results = []
    for (virus, horizon), g in m.groupby(["virus", "horizon"], sort=True):
        results.append({
            "virus": virus, "horizon": int(horizon), "n": int(len(g)),
            "target_weeks": sorted(d.date().isoformat() for d in g["target_week"].unique()),
            "model_mae": float((g["actual"] - g["forecast"]).abs().mean()),
            "b1_mae": float((g["actual"] - g["last_value"]).abs().mean()),
            "coverage80": float(g["actual"].between(g["lo80"], g["hi80"]).mean()),
            "coverage95": float(g["actual"].between(g["lo95"], g["hi95"]).mean()),
        })
    return {"logged_origins": len(files), "scored_rows": int(len(m)), "results": results}
