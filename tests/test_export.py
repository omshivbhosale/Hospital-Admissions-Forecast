import pandas as pd

from src.export import timeline, with_states
from src.states import states_table


def test_every_state_row_gets_its_name_and_region():
    t = with_states(pd.DataFrame({"jurisdiction": ["MI", "USA"], "virus": ["flu", "flu"]}), states_table())
    assert t["jurisdiction"].tolist() == ["MI"]  # aggregates are dropped
    assert t[["state_name", "hhs_region", "virus_name"]].iloc[0].tolist() == ["Michigan", "Region 5", "Influenza"]


def test_timeline_puts_history_before_the_forecasts():
    weeks = pd.date_range("2026-01-03", periods=40, freq="7D")
    actuals = pd.DataFrame({"jurisdiction": "MI", "virus": "flu", "week": weeks, "admissions": 1.0,
                            "in_reporting_gap": False})
    origin = weeks[-1]
    latest = pd.DataFrame({"jurisdiction": "MI", "virus": "flu", "origin_week": origin, "horizon": [1, 2, 3, 4],
                           "target_week": [origin + pd.Timedelta(weeks=h) for h in (1, 2, 3, 4)],
                           "forecast": 2.0, "lo80": 1.0, "hi80": 3.0, "lo95": 0.5, "hi95": 4.0})
    t = timeline(actuals, latest)
    hist, fc = t[t["kind"] == "actual"], t[t["kind"] == "forecast"]
    assert len(hist) == 26 and hist["week"].max() == origin
    assert len(fc) == 4 and fc["week"].min() > origin
