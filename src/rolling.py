"""Rolling-origin backtest with expanding-window refits.

For every origin week in a season, the forecast comes from a model trained only on targets that were
already reported at that point. Models are refit every REFIT_EVERY origin weeks, the way a forecasting
team would retrain during a season, rather than once before it.
"""

import numpy as np
import pandas as pd

from src.models import FEATURES, build_pool, enough_history, fit_quantile_models, predict_quantiles

REFIT_EVERY = 4  # origin weeks per refit


def _seasonal_reference(d: pd.DataFrame) -> pd.Series:
    """Log value 52 weeks before each target week (missing inside the 2024 gap, which is masked in y_now)."""
    return d.set_index(["jurisdiction", "week"])["y_now"]


def rolling_predictions(df: pd.DataFrame, target: str, horizon: int, window, refit_every: int = REFIT_EVERY) -> pd.DataFrame:
    """Quantile forecasts for every origin whose target week falls inside `window`.

    Returns one row per (state, origin), log-scale quantiles plus the actual value and both baselines.
    An empty frame means there was never enough history to fit (for example RSV before 2024).
    """
    d = build_pool(df, target, horizon)
    tgt = f"target_h{horizon}"
    tw = d["week"] + pd.Timedelta(weeks=horizon)
    scored = d[tw.between(*window)].dropna(subset=[tgt, "y_now"])
    origins = np.sort(scored["week"].unique())
    ref = _seasonal_reference(d)

    pieces = []
    for i in range(0, len(origins), refit_every):
        block = origins[i:i + refit_every]
        refit_week = pd.Timestamp(block[0])
        # Only targets reported by the first origin of the block: nothing the forecaster could not have known
        train = d[tw <= refit_week].dropna(subset=[tgt])
        if not enough_history(train):
            continue
        if (tw[train.index] > refit_week).any():
            raise AssertionError(f"training targets after refit week {refit_week.date()}")

        rows = scored[scored["week"].isin(block)]
        q = predict_quantiles(fit_quantile_models(train, horizon), rows[FEATURES])
        piece = pd.DataFrame({
            "virus": target,
            "jurisdiction": rows["jurisdiction"].to_numpy(),
            "origin_week": rows["week"].to_numpy(),
            "target_week": (rows["week"] + pd.Timedelta(weeks=horizon)).to_numpy(),
            "horizon": horizon,
            "refit_week": refit_week,
            "train_rows": len(train),
            "y": rows[tgt].to_numpy(),
            "y_now": rows["y_now"].to_numpy(),
        })
        piece[q.columns] = q.to_numpy()
        pieces.append(piece)

    if not pieces:
        return pd.DataFrame()
    out = pd.concat(pieces, ignore_index=True)
    key = pd.MultiIndex.from_arrays([out["jurisdiction"], out["target_week"] - pd.Timedelta(weeks=52)])
    out["y_ref"] = ref.reindex(key).to_numpy()
    return out
