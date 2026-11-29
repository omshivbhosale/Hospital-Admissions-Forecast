"""Rolling-origin backtest helpers. A forecast made at an origin week may only see weeks up to that origin."""

import json
from pathlib import Path

import pandas as pd

HORIZONS = (1, 2, 3, 4)
TERRITORIES = {"AS", "GU", "MP", "PR", "VI"}
AGGREGATES = {"USA"} | {f"Region {i}" for i in range(1, 11)}
VALIDATION = (pd.Timestamp("2024-11-01"), pd.Timestamp("2025-10-31"))
TEST = (pd.Timestamp("2025-11-01"), pd.Timestamp("2026-10-31"))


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


def write_baseline_report(df: pd.DataFrame, path: str = "reports/backtest_baselines.json") -> None:
    """Write MAE per virus, horizon and window for both baselines."""
    states = state_codes(df)
    report = {
        "notes": {
            "headline_pool": "50 states and DC",
            "validation_window": [str(VALIDATION[0].date()), str(VALIDATION[1].date())],
            "test_window": [str(TEST[0].date()), str(TEST[1].date())],
        }
    }
    for target in ["covid", "flu", "rsv"]:
        errs = baseline_errors(df, target)
        report[target] = {}
        for label, jurisdictions, window in [
            ("states_validation", states, VALIDATION),
            ("states_test", states, TEST),
            ("michigan_validation", ["MI"], VALIDATION),
            ("michigan_test", ["MI"], TEST),
            ("usa_validation", ["USA"], VALIDATION),
            ("usa_test", ["USA"], TEST),
        ]:
            m = mae_by_horizon(errs, jurisdictions=jurisdictions, window=window)
            report[target][label] = {
                str(h): {"b1_mae": round(float(r.b1_mae), 2), "b2_mae": round(float(r.b2_mae), 2), "n": int(r.n)}
                for h, r in m.iterrows()
            }
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(report, indent=2))