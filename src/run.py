"""The whole pipeline: download -> clean -> rolling backtests -> calibration -> scores -> live forecasts -> tables.

Seasons (by target week):
  calibration  2023-11 to 2024-04  sets the validation season's interval offsets
  validation   2024-11 to 2025-10  every modeling choice is judged here
  test         2025-11 to 2026-10  scored only with --final; its offsets come from validation
  live         2026-11 onwards     forecasts logged before CDC reports the weeks, scored as they are reported
"""

import json
import time
from pathlib import Path

import pandas as pd

from src.backtest import CALIBRATION, HORIZONS, TEST, VALIDATION, state_codes
from src.calibrate import apply_offsets, interval_diagnosis, season_offsets
from src.clean import latest_raw_file, load_tidy
from src.data import download
from src.evaluate import round_floats, score_season
from src.export import export_tables
from src.forecast import all_latest, log_forecasts, score_log
from src.hubs import HUB_DIR, compare_with_hubs, download_hubs, load_hub
from src.rolling import rolling_predictions

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
PROCESSED = ROOT / "data" / "processed"
VIRUSES = ("covid", "flu", "rsv")
DATE_COLUMNS = ["origin_week", "target_week", "refit_week"]


def _write_json(name: str, obj) -> None:
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / name).write_text(json.dumps(round_floats(obj), indent=2))


def season_predictions(df: pd.DataFrame, season: str, window, raw_stem: str) -> pd.DataFrame:
    """Rolling forecasts for one season, all viruses and horizons, cached per raw data snapshot."""
    cache = PROCESSED / f"preds_{season}_{raw_stem}.csv"
    if cache.exists():
        return pd.read_csv(cache, parse_dates=DATE_COLUMNS)
    frames = []
    for virus in VIRUSES:
        for h in HORIZONS:
            start = time.time()
            p = rolling_predictions(df, virus, h, window)
            print(f"  {season} {virus} h{h}: {len(p):,} forecasts | {time.time() - start:.0f}s", flush=True)
            if not p.empty:
                frames.append(p)
    out = pd.concat(frames, ignore_index=True)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    out.to_csv(cache, index=False)
    return out


def offsets_from(cal_preds: pd.DataFrame) -> dict:
    """{(virus, horizon): offsets} from the previous season's forecasts."""
    out = {}
    for v in VIRUSES:
        for h in HORIZONS:
            cal = cal_preds[(cal_preds["virus"] == v) & (cal_preds["horizon"] == h)]
            out[(v, h)] = season_offsets(cal)
    return out


def calibrated(preds: pd.DataFrame, offsets: dict, season: str) -> pd.DataFrame:
    parts = [apply_offsets(g, offsets[(v, h)]) for (v, h), g in preds.groupby(["virus", "horizon"], sort=True)]
    return pd.concat(parts, ignore_index=True).assign(season=season)


def offsets_report(offsets: dict, source: str) -> dict:
    return {"calibrated_on": source, **{
        f"{v} h{h}": {"rows": o["n"], "offset80_log": o[80], "offset95_log": o[95]} for (v, h), o in offsets.items()
    }}


def main(final: bool = False, skip_download: bool = False) -> None:
    start = time.time()
    if not skip_download:
        download()
    raw = latest_raw_file()
    df = load_tidy(raw)
    slices = {"states": state_codes(df), "MI": ["MI"]}
    _write_json("data_summary.json", {
        "raw_file": raw.name, "rows": int(len(df)), "jurisdictions": int(df["jurisdiction"].nunique()),
        "first_week": str(df["week"].min().date()), "last_week": str(df["week"].max().date()),
    })
    print(f"data: {raw.name}, {len(df):,} rows, last week {df['week'].max().date()}")

    cal = season_predictions(df, "calibration", CALIBRATION, raw.stem)
    val = season_predictions(df, "validation", VALIDATION, raw.stem)
    val_offsets = offsets_from(cal)
    val_scored = calibrated(val, val_offsets, "validation")
    records = {"validation": score_season(val_scored, slices)}
    _write_json("scores_validation.json", records["validation"])
    calibration = {"validation": offsets_report(val_offsets, "calibration season 2023-11 to 2024-04")}
    diagnosis = {"validation": interval_diagnosis(cal, val, val_offsets)}
    scored, live_offsets, live_source = [val_scored], offsets_from(val), "validation season"

    if final:
        test = season_predictions(df, "test", TEST, raw.stem)
        test_offsets = offsets_from(val)
        test_scored = calibrated(test, test_offsets, "test")
        records["test"] = score_season(test_scored, slices)
        _write_json("scores_test.json", records["test"])
        calibration["test"] = offsets_report(test_offsets, "validation season 2024-11 to 2025-10")
        diagnosis["test"] = interval_diagnosis(val, test, test_offsets)
        scored.append(test_scored)
        live_offsets, live_source = offsets_from(test), "test season"
    calibration["live"] = offsets_report(live_offsets, live_source)
    _write_json("calibration.json", calibration)
    _write_json("interval_diagnosis.json", diagnosis)

    if not skip_download or not HUB_DIR.exists():
        download_hubs()
    hubs = pd.concat([load_hub(v) for v in VIRUSES], ignore_index=True)
    _write_json("hub_comparison.json", compare_with_hubs(pd.concat(scored, ignore_index=True), hubs))

    latest = all_latest(df, live_offsets, VIRUSES)
    log_path = log_forecasts(latest)
    _write_json("live_scores.json", score_log(df))
    print(f"live forecasts from {latest['origin_week'].iloc[0].date()} logged to {log_path.relative_to(ROOT)}")

    predictions = pd.concat(scored, ignore_index=True)
    scores = pd.DataFrame([
        {"season": season, **{k: v for k, v in r.items() if k != "gain_vs_b1_ci95"},
         "gain_ci_lo": r["gain_vs_b1_ci95"][0], "gain_ci_hi": r["gain_vs_b1_ci95"][1]}
        for season, recs in records.items() for r in recs
    ])
    export_tables(df, predictions, scores, latest)
    print(f"done | {(time.time() - start) / 60:.1f} min")
