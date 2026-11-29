from src.backtest import TEST, VALIDATION


def test_test_season_comes_after_validation():
    assert TEST[0] > VALIDATION[1]