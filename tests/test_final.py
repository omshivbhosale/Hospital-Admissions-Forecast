from src.backtest import CALIBRATION, LIVE_START, TEST, VALIDATION


def test_seasons_are_in_order_and_do_not_overlap():
    assert CALIBRATION[1] < VALIDATION[0] < VALIDATION[1] < TEST[0] < TEST[1] < LIVE_START
