"""Compare against the CDC forecast hub ensembles: FluSight (influenza), COVID-19 and RSV.

Each hub publishes a weekly ensemble of the teams' quantile forecasts. A hub forecast with reference date R and
horizon k targets the week ending R + 7k, made when data up to the week ending R - 7 were available, so it lines
up with this project's forecast from origin R - 7 at horizon k + 1.

Both forecasts are scored against the same reported admissions, on the rows where both exist, using the median
and the 80% and 95% intervals (hub quantiles 0.1/0.9 and 0.025/0.975).

Caveat: the hub ensembles were made in real time, from data as first reported. This project's backtest uses
the later, revised data as inputs, which favors it.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import requests

from src.evaluate import bootstrap_diff, row_wis

HUB_DIR = Path(__file__).resolve().parents[1] / "data" / "hubs"
FIRST_REFERENCE_DATE = "2024-10-01"
HUBS = {
    "flu": ("cdcepi/FluSight-forecast-hub", "FluSight-ensemble", "wk inc flu hosp"),
    "covid": ("CDCgov/covid19-forecast-hub", "CovidHub-ensemble", "wk inc covid hosp"),
    "rsv": ("CDCgov/rsv-forecast-hub", "RSVHub-ensemble", "wk inc rsv hosp"),
}
MIN_WEEKS = 10  # a season, virus and horizon needs this many shared target weeks to be reported
HUB_QUANTILES = {0.025: "hub_lo95", 0.1: "hub_lo80", 0.5: "hub_forecast", 0.9: "hub_hi80", 0.975: "hub_hi95"}

STATE_FIPS = {
    "01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT", "10": "DE", "11": "DC",
    "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL", "18": "IN", "19": "IA", "20": "KS", "21": "KY",
    "22": "LA", "23": "ME", "24": "MD", "25": "MA", "26": "MI", "27": "MN", "28": "MS", "29": "MO", "30": "MT",
    "31": "NE", "32": "NV", "33": "NH", "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND", "39": "OH",
    "40": "OK", "41": "OR", "42": "PA", "44": "RI", "45": "SC", "46": "SD", "47": "TN", "48": "TX", "49": "UT",
    "50": "VT", "51": "VA", "53": "WA", "54": "WV", "55": "WI", "56": "WY",
}


def download_hubs(hub_dir: Path = HUB_DIR) -> None:
    """Save each hub ensemble's weekly files from FIRST_REFERENCE_DATE on; files already saved are skipped."""
    for virus, (repo, model, _) in HUBS.items():
        folder = hub_dir / virus
        folder.mkdir(parents=True, exist_ok=True)
        listing = requests.get(f"https://api.github.com/repos/{repo}/contents/model-output/{model}", timeout=60)
        listing.raise_for_status()
        for item in listing.json():
            name = item["name"]
            if not name.endswith(".csv") or name[:10] < FIRST_REFERENCE_DATE or (folder / name).exists():
                continue
            response = requests.get(item["download_url"], timeout=60)
            response.raise_for_status()
            (folder / name).write_bytes(response.content)
        print(f"hub {virus}: {len(list(folder.glob('*.csv')))} files")


def tidy_hub(raw: pd.DataFrame, target: str) -> pd.DataFrame:
    """One row per state, origin and horizon, in this project's terms, with the hub's median and intervals."""
    q = raw[(raw["target"] == target) & (raw["output_type"] == "quantile") & raw["horizon"].between(0, 3)].copy()
    q["level"] = q["output_type_id"].astype(float).round(3)
    q = q[q["level"].isin(HUB_QUANTILES)]
    q["jurisdiction"] = q["location"].astype(str).str.zfill(2).map(STATE_FIPS)
    q = q.dropna(subset=["jurisdiction"])
    reference = pd.to_datetime(q["reference_date"])
    q["origin_week"] = reference - pd.Timedelta(weeks=1)
    q["target_week"] = pd.to_datetime(q["target_end_date"])
    q["horizon"] = q["horizon"].astype(int) + 1
    wide = q.pivot_table(index=["jurisdiction", "origin_week", "target_week", "horizon"], columns="level",
                         values="value", aggfunc="first").rename(columns=HUB_QUANTILES).reset_index()
    wide.columns.name = None
    return wide.dropna(subset=list(HUB_QUANTILES.values()))


def load_hub(virus: str, hub_dir: Path = HUB_DIR) -> pd.DataFrame:
    _, _, target = HUBS[virus]
    files = sorted((hub_dir / virus).glob("*.csv"))
    if not files:
        return pd.DataFrame()
    raw = pd.concat([pd.read_csv(f, dtype={"location": str}) for f in files], ignore_index=True)
    return tidy_hub(raw, target).assign(virus=virus)


def compare_rows(p: pd.DataFrame) -> dict:
    """Model vs hub ensemble on rows that have both, for one season, virus and horizon."""
    p = p.assign(wis_model=row_wis(p), wis_hub=row_wis(p, prefix="hub_"))
    out = {"n": int(len(p)), "weeks": int(p["target_week"].nunique()),
           "model_mae": float((p["actual"] - p["forecast"]).abs().mean()),
           "hub_mae": float((p["actual"] - p["hub_forecast"]).abs().mean()),
           "model_wis": float(p["wis_model"].mean()), "hub_wis": float(p["wis_hub"].mean())}
    out["relative_wis"] = out["model_wis"] / out["hub_wis"] if out["hub_wis"] > 0 else None
    out["hub_minus_model_wis_ci95"] = list(bootstrap_diff(p, "wis_hub", "wis_model"))
    for level in (80, 95):
        for who, prefix in (("model", ""), ("hub", "hub_")):
            inside = (p["actual"] >= p[f"{prefix}lo{level}"]) & (p["actual"] <= p[f"{prefix}hi{level}"])
            out[f"{who}_coverage{level}"] = float(inside.mean())
    per_state = p.groupby("jurisdiction")[["wis_model", "wis_hub"]].mean()
    out["share_of_states_model_better"] = float((per_state["wis_model"] < per_state["wis_hub"]).mean())
    return out


def compare_with_hubs(scored: pd.DataFrame, hubs: pd.DataFrame) -> list[dict]:
    """One record per season, virus and horizon where the hub has forecasts for at least MIN_WEEKS of the same weeks."""
    keys = ["virus", "jurisdiction", "origin_week", "target_week", "horizon"]
    both = scored.merge(hubs, on=keys, how="inner")
    records = []
    for (season, virus, horizon), p in both.groupby(["season", "virus", "horizon"], sort=True):
        if p["target_week"].nunique() < MIN_WEEKS:
            continue
        records.append({"season": season, "virus": virus, "horizon": int(horizon), **compare_rows(p)})
    return records
