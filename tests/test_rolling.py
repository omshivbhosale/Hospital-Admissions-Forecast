import pandas as pd

import src.rolling as rolling
from tests.helpers import synthetic_states

WINDOW = (pd.Timestamp("2024-01-01"), pd.Timestamp("2024-06-30"))


def test_every_forecast_comes_from_a_model_trained_before_its_origin(monkeypatch):
    df = synthetic_states()
    seen = []
    original = rolling.fit_quantile_models

    def spy(train, horizon, *args, **kwargs):
        seen.append((train["week"] + pd.Timedelta(weeks=horizon)).max())
        return original(train, horizon, *args, **kwargs)

    monkeypatch.setattr(rolling, "fit_quantile_models", spy)
    p = rolling.rolling_predictions(df, "covid", 2, WINDOW)
    refits = sorted(p["refit_week"].unique())
    assert len(seen) == len(refits)
    for latest_target, refit in zip(seen, refits):
        assert latest_target <= refit  # only targets already reported at the refit
    assert (p["refit_week"] <= p["origin_week"]).all()


def test_targets_fall_inside_the_window_and_refits_are_four_weeks_apart():
    p = rolling.rolling_predictions(synthetic_states(), "covid", 1, WINDOW)
    assert p["target_week"].between(*WINDOW).all()
    gaps = pd.Series(sorted(p["refit_week"].unique())).diff().dropna()
    assert (gaps == pd.Timedelta(weeks=rolling.REFIT_EVERY)).all()


def test_too_little_history_gives_no_forecasts():
    few_states = synthetic_states(n_states=10)
    assert rolling.rolling_predictions(few_states, "covid", 1, WINDOW).empty
