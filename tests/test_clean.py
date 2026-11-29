import pandas as pd
import pytest

from src.clean import clean


def row(week, jur="MI", covid="10.0", flu="5.0", rsv="1.0"):
    return {
        "weekendingdate": f"{week}T00:00:00.000",
        "jurisdiction": jur,
        "totalconfc19newadm": covid,
        "totalconfflunewadm": flu,
        "totalconfrsvnewadm": rsv,
        "totalconfc19newadmperchosprep": "90.0",
        "respseason": "2023-2024",
    }


def test_values_become_numbers():
    out = clean([row("2024-01-06")])
    assert out["covid"].dtype.kind == "f"
    assert out.loc[0, "covid"] == 10.0


def test_missing_stays_missing_not_zero():
    out = clean([row("2024-01-06", covid="")])
    assert pd.isna(out.loc[0, "covid"])


def test_duplicate_week_raises():
    with pytest.raises(ValueError):
        clean([row("2024-01-06"), row("2024-01-06")])


def test_gap_flag_covers_may_to_october_2024():
    out = clean([row("2024-04-27"), row("2024-05-04"), row("2024-10-26"), row("2024-11-02")])
    assert out["in_reporting_gap"].tolist() == [False, True, True, False]