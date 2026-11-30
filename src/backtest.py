"""Rolling-origin backtest helpers. A forecast made at an origin week may only see weeks up to that origin."""

import pandas as pd

HORIZONS = (1, 2, 3, 4)
TERRITORIES = {"AS", "GU", "MP", "PR", "VI"}
AGGREGATES = {"USA"} | {f"Region {i}" for i in range(1, 11)}
# Seasons, by target week. Each season's intervals are calibrated on the season before it.
CALIBRATION = (pd.Timestamp("2023-11-01"), pd.Timestamp("2024-04-30"))  # last full winter before the 2024 gap
VALIDATION = (pd.Timestamp("2024-11-01"), pd.Timestamp("2025-10-31"))
TEST = (pd.Timestamp("2025-11-01"), pd.Timestamp("2026-10-31"))
LIVE_START = pd.Timestamp("2026-11-01")  # forecasts for target weeks from here on are scored as they are reported


def state_codes(df: pd.DataFrame) -> list[str]:
    """The 50 states and DC: the pool for headline results."""
    return sorted(set(df["jurisdiction"]) - TERRITORIES - AGGREGATES)


def history_up_to(df: pd.DataFrame, origin: pd.Timestamp) -> pd.DataFrame:
    """Rows known at the origin week: the origin itself and everything before it."""
    return df[df["week"] <= origin]


def assert_no_future(train: pd.DataFrame, origin: pd.Timestamp) -> None:
    """Raise if any training row is dated after the origin."""
    if (train["week"] > origin).any():
        raise AssertionError(f"training data contains weeks after origin {origin.date()}")


def baseline_errors(df: pd.DataFrame, target: str) -> pd.DataFrame:
    """For each origin week and horizon 1-4: the actual value, the target week, and both baselines.

    B1 = value at the origin (last value carried forward).
    B2 = value 52 weeks before the target week (same week last season).
    Rows whose origin, target, or seasonal reference touches the 2024 reporting gap are dropped.
    """
    g = df.sort_values(["jurisdiction", "week"]).set_index(["jurisdiction", "week"])
    val = g[target]
    gap = g["in_reporting_gap"].astype(bool)
    pieces = []
    for h in HORIZONS:
        actual = val.groupby(level=0).shift(-h)
        ref = val.groupby(level=0).shift(52 - h)
        gap_actual = gap.groupby(level=0).shift(-h).fillna(True).astype(bool)
        gap_ref = gap.groupby(level=0).shift(52 - h).fillna(True).astype(bool)
        scored = ~(gap | gap_actual | gap_ref) & actual.notna() & ref.notna() & val.notna()
        piece = pd.DataFrame({
            "horizon": h,
            "actual": actual[scored],
            "b1": val[scored],
            "b2": ref[scored],
        })
        piece["target"] = piece.index.get_level_values("week") + pd.Timedelta(weeks=h)
        pieces.append(piece)
    return pd.concat(pieces)


def mae_by_horizon(errors: pd.DataFrame, jurisdictions=None, window=None) -> pd.DataFrame:
    """Mean absolute error for each baseline, per horizon, optionally limited to some
    jurisdictions and to target weeks inside a (start, end) window."""
    e = errors.reset_index()
    if jurisdictions is not None:
        e = e[e["jurisdiction"].isin(jurisdictions)]
    if window is not None:
        e = e[e["target"].between(*window)]
    e = e.assign(
        err_b1=(e["actual"] - e["b1"]).abs(),
        err_b2=(e["actual"] - e["b2"]).abs(),
    )
    return e.groupby("horizon").agg(
        b1_mae=("err_b1", "mean"),
        b2_mae=("err_b2", "mean"),
        n=("actual", "size"),
    )
