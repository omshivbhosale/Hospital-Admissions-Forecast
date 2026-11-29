import numpy as np
import pandas as pd
import pytest

from src.clean import clean
from src.features import add_features, add_target

def synthetic(n_weeks):
    """One jurisdiction whose COVID value at week i is exactly i."""
    start = pd.Timestamp("2021-01-02")
    rows = []
    for i in range(n_weeks):
        rows.append({
            "weekendingdate": (start + pd.Timedelta(weeks=i)).strftime("%Y-%m-%dT00:00:00.000"),
            "jurisdiction": "MI",
            "totalconfc19newadm": str(float(i)),
            "totalconfflunewadm": "1",
            "totalconfrsvnewadm": "1",
            "totalconfc19newadmperchosprep": "90",
            "respseason": "x",
        })
    return clean(rows)


def test_lag_uses_only_past_weeks():
    d = add_features(synthetic(20), "covid")
    row = d.iloc[10]  # the week with value 10
    assert row["y_now"] == pytest.approx(np.log1p(10))
    assert row["lag1"] == pytest.approx(np.log1p(9))


def test_rolling_mean_excludes_future_weeks():
    d = add_features(synthetic(20), "covid")
    row = d.iloc[10]
    expected = np.mean([np.log1p(i) for i in range(7, 11)])  # weeks 7 to 10 only
    assert row["mean4"] == pytest.approx(expected)


def test_target_is_the_value_h_weeks_ahead():
    d = add_target(add_features(synthetic(20), "covid"), 3)
    assert d.iloc[10]["target_h3"] == pytest.approx(np.log1p(13))