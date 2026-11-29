import pandas as pd

from src.backtest import baseline_errors, mae_by_horizon
from src.clean import clean


def synthetic(n_weeks):
    """One jurisdiction whose COVID value rises by exactly 1 each week."""
    start = pd.Timestamp("2021-01-02")
    rows = []
    for i in range(n_weeks):
        week = (start + pd.Timedelta(weeks=i)).strftime("%Y-%m-%dT00:00:00.000")
        rows.append({
            "weekendingdate": week,
            "jurisdiction": "MI",
            "totalconfc19newadm": str(float(i)),
            "totalconfflunewadm": "1",
            "totalconfrsvnewadm": "1",
            "totalconfc19newadmperchosprep": "90",
            "respseason": "x",
        })
    return clean(rows)


def test_b1_is_horizon_steps_behind():
    errs = baseline_errors(synthetic(120), "covid")
    assert ((errs["actual"] - errs["b1"]) == errs["horizon"]).all()


def test_b2_is_exactly_one_year_behind():
    errs = baseline_errors(synthetic(120), "covid")
    assert ((errs["actual"] - errs["b2"]) == 52).all()


def test_mae_matches_the_known_errors():
    m = mae_by_horizon(baseline_errors(synthetic(120), "covid"))
    assert m.loc[3, "b1_mae"] == 3
    assert m.loc[2, "b2_mae"] == 52

def test_window_and_jurisdiction_filters():
    errs = baseline_errors(synthetic(120), "covid")
    start, end = pd.Timestamp("2021-06-01"), pd.Timestamp("2021-06-30")
    inside = errs.reset_index()
    inside = inside[inside["target"].between(start, end)]
    assert mae_by_horizon(errs, window=(start, end))["n"].sum() == len(inside)
    assert mae_by_horizon(errs, jurisdictions=["XX"])["n"].sum() == 0