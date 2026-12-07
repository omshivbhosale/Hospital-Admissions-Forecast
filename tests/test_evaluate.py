import numpy as np
import pandas as pd
import pytest

from src.evaluate import bootstrap_gain, interval_score, row_wis, score_rows


def test_interval_score_is_width_when_inside_and_adds_a_penalty_when_outside():
    assert interval_score([5], [0], [10], 80) == pytest.approx(10)
    # 2 below the lower edge: width 10 + (2 / 0.2) * 2 = 30
    assert interval_score([-2], [0], [10], 80) == pytest.approx(30)


def frame(n_weeks=10):
    weeks = pd.date_range("2025-01-04", periods=n_weeks, freq="7D")
    rows = []
    for w in weeks:
        for j in ("MI", "OH"):
            rows.append({"target_week": w, "jurisdiction": j, "actual": 10.0, "forecast": 9.0, "b1": 7.0,
                         "b2": np.nan if j == "OH" else 4.0, "lo80": 8.0, "hi80": 12.0, "lo95": 6.0, "hi95": 14.0,
                         "calibrated80": True, "calibrated95": True})
    return pd.DataFrame(rows)


def test_identical_weeks_give_an_exact_bootstrap_interval():
    lo, hi = bootstrap_gain(frame())
    assert lo == pytest.approx(2.0) and hi == pytest.approx(2.0)  # B1 error 3, model error 1


def test_b2_is_compared_with_the_model_on_the_same_rows():
    s = score_rows(frame())
    assert s["n"] == 20 and s["n_b2"] == 10
    assert s["b2_mae"] == pytest.approx(6.0) and s["model_mae_b2_rows"] == pytest.approx(1.0)
    assert s["coverage80"] == 1.0 and s["share_of_states_won"] == 1.0


def test_wis_by_hand_inside_and_outside_the_intervals():
    p = frame(1).iloc[:1]
    # 0.5 * 1 + 0.1 * 4 + 0.025 * 8 = 1.1, divided by K + 0.5 = 2.5
    assert row_wis(p).iloc[0] == pytest.approx(0.44)
    miss = p.assign(actual=20.0)
    # 0.5 * 11 + 0.1 * (4 + 10 * 8) + 0.025 * (8 + 40 * 6) = 20.1
    assert row_wis(miss).iloc[0] == pytest.approx(20.1 / 2.5)


def test_wis_of_a_point_forecast_is_its_absolute_error():
    p = frame(1).iloc[:1].assign(lo80=9.0, hi80=9.0, lo95=9.0, hi95=9.0)
    assert row_wis(p).iloc[0] == pytest.approx(1.0)
    assert score_rows(frame(), bootstrap=False)["wis"] == pytest.approx(0.44)
