import pandas as pd
import pytest

from src.hubs import MIN_WEEKS, compare_with_hubs, tidy_hub

QUANTILES = (0.01, 0.025, 0.1, 0.5, 0.9, 0.975)


def hub_file(reference="2025-12-06", locations=("26", "US", "1"), horizons=(-1, 0, 1)):
    rows = []
    for loc in locations:
        for h in horizons:
            target_end = (pd.Timestamp(reference) + pd.Timedelta(weeks=h)).date().isoformat()
            for q in QUANTILES:
                rows.append({"reference_date": reference, "location": loc, "horizon": h, "target": "wk inc flu hosp",
                             "target_end_date": target_end, "output_type": "quantile", "output_type_id": q,
                             "value": 100 * q})
            rows.append({"reference_date": reference, "location": loc, "horizon": h, "target": "wk flu hosp rate change",
                         "target_end_date": target_end, "output_type": "pmf", "output_type_id": "increase", "value": 0.5})
    return pd.DataFrame(rows)


def test_hub_rows_line_up_with_this_projects_origin_and_horizon():
    t = tidy_hub(hub_file(), "wk inc flu hosp")
    assert set(t["jurisdiction"]) == {"MI", "AL"}  # "US" dropped, "1" read as FIPS 01
    assert sorted(t["horizon"].unique()) == [1, 2]  # hub horizon 0 is one week after the last reported week
    mi = t[(t["jurisdiction"] == "MI") & (t["horizon"] == 1)].iloc[0]
    assert mi["origin_week"] == pd.Timestamp("2025-11-29") and mi["target_week"] == pd.Timestamp("2025-12-06")
    assert mi["hub_forecast"] == pytest.approx(50) and mi["hub_lo80"] == pytest.approx(10)
    assert mi["hub_hi95"] == pytest.approx(97.5)
    assert ((t["target_week"] - t["origin_week"]).dt.days == 7 * t["horizon"]).all()


def scored_and_hub(n_weeks, same=True):
    weeks = pd.date_range("2025-11-29", periods=n_weeks, freq="7D")
    rows = []
    for w in weeks:
        for j in ("MI", "OH"):
            rows.append({"season": "test", "virus": "flu", "jurisdiction": j, "origin_week": w,
                         "target_week": w + pd.Timedelta(weeks=1), "horizon": 1, "actual": 10.0, "forecast": 9.0,
                         "lo80": 8.0, "hi80": 12.0, "lo95": 6.0, "hi95": 14.0})
    scored = pd.DataFrame(rows)
    shift = 0.0 if same else 3.0
    hub = scored[["virus", "jurisdiction", "origin_week", "target_week", "horizon"]].assign(
        hub_forecast=9.0 - shift, hub_lo80=8.0 - shift, hub_hi80=12.0 - shift, hub_lo95=6.0 - shift, hub_hi95=14.0 - shift)
    return scored, hub


def test_identical_forecasts_tie_and_a_worse_hub_loses():
    rec = compare_with_hubs(*scored_and_hub(MIN_WEEKS))[0]
    assert rec["relative_wis"] == pytest.approx(1.0) and rec["hub_minus_model_wis_ci95"] == pytest.approx([0, 0])
    worse = compare_with_hubs(*scored_and_hub(MIN_WEEKS, same=False))[0]
    assert worse["hub_mae"] == pytest.approx(4.0) and worse["relative_wis"] < 1
    assert worse["hub_minus_model_wis_ci95"][0] > 0 and worse["share_of_states_model_better"] == 1.0


def test_too_few_shared_weeks_are_not_reported():
    assert compare_with_hubs(*scored_and_hub(MIN_WEEKS - 1)) == []


class FakeResponse:
    def __init__(self, payload=None, content=b""):
        self.payload, self.content = payload, content

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


def test_download_keeps_recent_csv_files_and_skips_saved_ones(tmp_path, monkeypatch):
    import src.hubs as hubs
    listing = [{"name": "2023-10-14-FluSight-ensemble.csv", "download_url": "u/old"},
               {"name": "2025-12-06-FluSight-ensemble.csv", "download_url": "u/new"},
               {"name": "metadata.yml", "download_url": "u/meta"}]
    calls = []

    def fake_get(url, timeout):
        calls.append(url)
        return FakeResponse(payload=listing) if "api.github.com" in url else FakeResponse(content=b"a,b\n")

    monkeypatch.setattr(hubs.requests, "get", fake_get)
    monkeypatch.setattr(hubs, "HUBS", {"flu": hubs.HUBS["flu"]})
    hubs.download_hubs(tmp_path)
    assert [p.name for p in (tmp_path / "flu").glob("*.csv")] == ["2025-12-06-FluSight-ensemble.csv"]
    assert calls.count("u/new") == 1 and "u/old" not in calls
    hubs.download_hubs(tmp_path)
    assert calls.count("u/new") == 1  # already saved, not downloaded again
