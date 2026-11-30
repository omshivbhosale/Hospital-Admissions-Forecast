import pandas as pd

from src.forecast import LOG_COLUMNS, log_forecasts, score_log
from tests.helpers import synthetic_states


def logged(origin="2026-11-14", forecast=100.0):
    o = pd.Timestamp(origin)
    return pd.DataFrame([{
        "virus": "covid", "jurisdiction": "AL", "origin_week": o, "target_week": o + pd.Timedelta(weeks=1),
        "horizon": 1, "forecast": forecast, "lo80": 90.0, "hi80": 110.0, "lo95": 80.0, "hi95": 120.0,
        "last_value": 95.0, "calibrated80": True, "calibrated95": True,
    }])[LOG_COLUMNS]


def test_a_logged_origin_is_never_overwritten(tmp_path):
    path = log_forecasts(logged(forecast=100.0), tmp_path)
    log_forecasts(logged(forecast=999.0), tmp_path)
    assert pd.read_csv(path)["forecast"].iloc[0] == 100.0


def test_only_reported_live_weeks_are_scored(tmp_path):
    df = synthetic_states(n_weeks=260, start="2021-12-04")  # runs past 2026-11-21
    log_forecasts(logged("2026-11-14"), tmp_path)
    log_forecasts(logged("2030-01-05"), tmp_path)  # target not reported yet
    out = score_log(df, tmp_path)
    assert out["logged_origins"] == 2
    assert out["scored_rows"] == 1
