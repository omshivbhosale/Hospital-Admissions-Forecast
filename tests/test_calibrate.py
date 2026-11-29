import numpy as np
import pytest

from src.calibrate import cqr_offset


def test_offset_covers_80_percent_of_calibration_points():
    # Interval is [0, 1] for every point. The scores are the distance outside that interval.
    y = np.array([-2, -1, 0, 1, 2, 3, 4, 5, 6, 7], dtype=float)
    lo = np.zeros(10)
    hi = np.ones(10)
    # Sorted scores: 0,0,1,1,2,2,3,4,5,6. The 90th percentile (the finite-sample 80% level) is 5.1.
    assert cqr_offset(y, lo, hi) == pytest.approx(5.1)