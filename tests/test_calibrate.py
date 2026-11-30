import numpy as np
import pandas as pd
import pytest

from src.calibrate import apply_offsets, cqr_offset, season_offsets


def test_offset_covers_80_percent_of_calibration_points():
    # Interval is [0, 1] for every point. The scores are the distance outside that interval.
    y = np.array([-2, -1, 0, 1, 2, 3, 4, 5, 6, 7], dtype=float)
    lo = np.zeros(10)
    hi = np.ones(10)
    # Sorted scores: 0,0,1,1,2,2,3,4,5,6. The 90th percentile (the finite-sample 80% level) is 5.1.
    assert cqr_offset(y, lo, hi) == pytest.approx(5.1)


def preds(n=3):
    return pd.DataFrame({
        "y": np.log1p([10.0] * n), "y_now": np.log1p([9.0] * n), "y_ref": [np.nan] * n,
        "q0.025": [1.0] * n, "q0.1": [1.5] * n, "q0.5": [2.0] * n, "q0.9": [2.5] * n, "q0.975": [3.0] * n,
    })


def test_no_offset_keeps_the_raw_interval():
    p = apply_offsets(preds(), {80: None, 95: None})
    assert p["lo80"].iloc[0] == pytest.approx(np.expm1(1.5))
    assert not p["calibrated80"].any()


def test_a_narrowing_offset_never_pushes_the_median_outside():
    p = apply_offsets(preds(), {80: -2.0, 95: -5.0})
    assert (p["lo80"] <= p["forecast"]).all() and (p["forecast"] <= p["hi80"]).all()
    assert (p["lo95"] <= p["forecast"]).all() and (p["forecast"] <= p["hi95"]).all()


def test_too_few_calibration_rows_means_no_offset():
    small = preds(10).assign(jurisdiction="MI")
    assert season_offsets(small) == {80: None, 95: None, "n": 10}
