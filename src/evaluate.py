"""Score forecasts against both baselines on exactly the same rows.

Every comparison uses one rule: a row counts when its origin and target weeks are reported and outside
the 2024 gap. The model and B1 are scored on all those rows; B2 needs the week one year before the
target, so B2 and the model are also compared on the subset where that week exists.
"""

import numpy as np
import pandas as pd

from src.models import INTERVALS

N_BOOT = 1000
SEED = 0


def interval_score(y, lo, hi, level: int) -> float:
    """Mean interval score (lower is better): width, plus a penalty for each miss scaled by 2 / alpha."""
    alpha = 1 - level / 100
    y, lo, hi = (np.asarray(a, dtype=float) for a in (y, lo, hi))
    score = (hi - lo) + (2 / alpha) * (lo - y) * (y < lo) + (2 / alpha) * (y - hi) * (y > hi)
    return float(score.mean())


def row_wis(p: pd.DataFrame, prefix: str = "") -> pd.Series:
    """Weighted interval score of every row (lower is better), the metric the CDC forecast hubs use.

    Built from the median and the 80% and 95% intervals in the columns {prefix}forecast, {prefix}lo80, ...:
    WIS = (0.5 * |y - median| + sum over intervals of alpha / 2 * interval score) / (K + 0.5), K = 2.
    """
    out = 0.5 * (p["actual"] - p[f"{prefix}forecast"]).abs()
    for level in INTERVALS:
        alpha = 1 - level / 100
        lo, hi, y = p[f"{prefix}lo{level}"], p[f"{prefix}hi{level}"], p["actual"]
        score = (hi - lo) + (2 / alpha) * ((lo - y).clip(lower=0) + (y - hi).clip(lower=0))
        out = out + alpha / 2 * score
    return out / (len(INTERVALS) + 0.5)


def bootstrap_diff(p: pd.DataFrame, a: str, b: str, n_boot: int = N_BOOT, seed: int = SEED) -> tuple[float, float]:
    """95% interval for mean(a) - mean(b) over rows, resampling whole target weeks.

    States in the same week share an epidemic, so weeks, not rows, are the independent units.
    """
    g = p.groupby("target_week").agg(a=(a, "sum"), b=(b, "sum"), n=(a, "size"))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), size=(n_boot, len(g)))
    n = g["n"].to_numpy()[idx].sum(axis=1)
    diff = (g["a"].to_numpy()[idx].sum(axis=1) - g["b"].to_numpy()[idx].sum(axis=1)) / n
    lo, hi = np.percentile(diff, [2.5, 97.5])
    return float(lo), float(hi)


def bootstrap_gain(p: pd.DataFrame, n_boot: int = N_BOOT, seed: int = SEED) -> tuple[float, float]:
    """95% interval for (B1 MAE - model MAE), resampling whole target weeks."""
    g = p.assign(e_m=(p["actual"] - p["forecast"]).abs(), e_b=(p["actual"] - p["b1"]).abs())
    return bootstrap_diff(g, "e_b", "e_m", n_boot, seed)


def share_of_states_won(p: pd.DataFrame) -> float:
    """Share of states where the model's MAE over the season is below B1's."""
    per_state = p.assign(e_m=(p["actual"] - p["forecast"]).abs(), e_b=(p["actual"] - p["b1"]).abs())
    per_state = per_state.groupby("jurisdiction")[["e_m", "e_b"]].mean()
    return float((per_state["e_m"] < per_state["e_b"]).mean())


def score_rows(p: pd.DataFrame, bootstrap: bool = True) -> dict:
    """All metrics for one set of rows (one season, virus, horizon and slice)."""
    err_m = (p["actual"] - p["forecast"]).abs()
    err_b1 = (p["actual"] - p["b1"]).abs()
    out = {
        "n": int(len(p)),
        "model_mae": float(err_m.mean()),
        "b1_mae": float(err_b1.mean()),
        "relative_mae": float(err_m.mean() / err_b1.mean()) if err_b1.mean() > 0 else None,
    }
    has_b2 = p["b2"].notna()
    out["n_b2"] = int(has_b2.sum())
    out["b2_mae"] = float((p.loc[has_b2, "actual"] - p.loc[has_b2, "b2"]).abs().mean()) if has_b2.any() else None
    out["model_mae_b2_rows"] = float(err_m[has_b2].mean()) if has_b2.any() else None
    for level in INTERVALS:
        inside = (p["actual"] >= p[f"lo{level}"]) & (p["actual"] <= p[f"hi{level}"])
        out[f"coverage{level}"] = float(inside.mean())
        out[f"interval_score{level}"] = interval_score(p["actual"], p[f"lo{level}"], p[f"hi{level}"], level)
        out[f"calibrated{level}"] = bool(p[f"calibrated{level}"].all())
    out["wis"] = float(row_wis(p).mean())
    if bootstrap:
        lo, hi = bootstrap_gain(p)
        out["gain_vs_b1_ci95"] = [lo, hi]
        out["share_of_states_won"] = share_of_states_won(p) if p["jurisdiction"].nunique() > 1 else None
    return out


def score_season(preds: pd.DataFrame, slices: dict) -> list[dict]:
    """One record per virus, horizon and slice. `slices` maps a name to a list of jurisdictions."""
    records = []
    for (virus, horizon), p in preds.groupby(["virus", "horizon"], sort=True):
        for name, jurisdictions in slices.items():
            rows = p[p["jurisdiction"].isin(jurisdictions)]
            if rows.empty:
                continue
            records.append({"virus": virus, "horizon": int(horizon), "slice": name, **score_rows(rows)})
    return records


def round_floats(x, digits: int = 4):
    """Round every float inside nested dicts and lists, for readable JSON reports."""
    if isinstance(x, float):
        return round(x, digits)
    if isinstance(x, dict):
        return {k: round_floats(v, digits) for k, v in x.items()}
    if isinstance(x, list):
        return [round_floats(v, digits) for v in x]
    return x
