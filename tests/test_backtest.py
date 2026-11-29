import pandas as pd
import pytest

from src.backtest import assert_no_future, history_up_to
from src.clean import clean


def make_df(weeks):
    rows = [
        {
            "weekendingdate": f"{w}T00:00:00.000",
            "jurisdiction": "MI",
            "totalconfc19newadm": "1",
            "totalconfflunewadm": "1",
            "totalconfrsvnewadm": "1",
            "totalconfc19newadmperchosprep": "90",
            "respseason": "2023-2024",
        }
        for w in weeks
    ]
    return clean(rows)


WEEKS = ["2024-01-06", "2024-01-13", "2024-01-20", "2024-01-27"]


def test_history_includes_origin_and_excludes_future():
    df = make_df(WEEKS)
    origin = pd.Timestamp("2024-01-13")
    hist = history_up_to(df, origin)
    assert hist["week"].tolist() == [pd.Timestamp("2024-01-06"), pd.Timestamp("2024-01-13")]


def test_guard_passes_on_clean_history():
    df = make_df(WEEKS)
    origin = pd.Timestamp("2024-01-13")
    assert_no_future(history_up_to(df, origin), origin)


def test_guard_catches_leaked_future_rows():
    df = make_df(WEEKS)
    origin = pd.Timestamp("2024-01-13")
    with pytest.raises(AssertionError):
        assert_no_future(df, origin)  # the full table, which includes the future


