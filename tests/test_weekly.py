import json

import pandas as pd

from src.forecast import log_forecasts
from src.weekly import REPORTS, live_offsets, run
from tests.helpers import synthetic_states
from tests.test_forecast import logged


def test_live_offsets_cover_every_virus_and_horizon():
    offsets = live_offsets(json.loads((REPORTS / "calibration.json").read_text()))
    assert set(offsets) == {(v, h) for v in ("covid", "flu", "rsv") for h in (1, 2, 3, 4)}
    assert all(isinstance(o[level], float) for o in offsets.values() for level in (80, 95))


def test_weekly_run_saves_once_and_scores_older_forecasts(tmp_path):
    df = synthetic_states(n_weeks=110, start="2024-11-02")  # last week: 2026-12-05
    log_forecasts(logged("2026-11-14"), tmp_path)
    paths = {"log_dir": tmp_path, "reports": tmp_path, "live_md": tmp_path / "LIVE.md", "today": "2026-12-11"}

    assert run(df, **paths)
    saved = pd.read_csv(tmp_path / "forecast_origin_2026-12-05.csv")
    assert set(saved["horizon"]) == {1, 2, 3, 4} and saved["target_week"].min() == "2026-12-12"
    scores = json.loads((tmp_path / "live_scores.json").read_text())
    assert scores["logged_origins"] == 2 and scores["scored_rows"] == 1
    text = (tmp_path / "LIVE.md").read_text()
    assert "| COVID-19 | 1 | 1 | 1 |" in text and "2026-12-05" in text

    (tmp_path / "LIVE.md").unlink()
    assert not run(df, **paths)  # same data again: nothing is written
    assert not (tmp_path / "LIVE.md").exists()
