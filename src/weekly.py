"""The weekly live run: download, forecast the next 4 weeks, score the older forecasts that CDC has now reported.

Run by GitHub Actions (.github/workflows/weekly.yml) after CDC's Friday update. It takes a few minutes because
it reuses the interval offsets in reports/calibration.json instead of repeating the backtests.
"""

import json
from datetime import date
from pathlib import Path

import pandas as pd

from src.backtest import HORIZONS
from src.clean import latest_raw_file, load_tidy
from src.data import download
from src.evaluate import round_floats
from src.forecast import LOG_DIR, all_latest, log_forecasts, score_log

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
VIRUS_NAMES = {"covid": "COVID-19", "flu": "Influenza", "rsv": "RSV"}


def live_offsets(report: dict) -> dict:
    """Interval offsets for live forecasts, from the "live" part of reports/calibration.json."""
    out = {}
    for key, o in report["live"].items():
        if isinstance(o, dict):
            virus, horizon = key.split(" h")
            out[(virus, int(horizon))] = {80: o["offset80_log"], 95: o["offset95_log"], "n": o["rows"]}
    return out


def track_record(scores: dict, latest: pd.DataFrame, today: str) -> str:
    """LIVE.md: how the logged forecasts did, and the newest national-total forecast."""
    origin = latest["origin_week"].iloc[0].date()
    lines = [
        "# Live track record", "",
        "Forecasts saved before CDC reported the target week, then scored once it did. A saved forecast is never",
        "changed: each file in [forecasts/log/](forecasts/log) is one week's forecasts, and its commit shows when it "
        "was made.", "",
        f"Updated {today}. Newest reported week: {origin}. Forecast rounds saved: {scores['logged_origins']}. "
        f"Forecasts scored so far: {scores['scored_rows']:,}.", "",
    ]
    if scores["results"]:
        lines += ["## Scores so far (50 states + DC)", "",
                  "| Virus | Weeks ahead | Forecasts | Target weeks | Model MAE | Last-value MAE | 80% interval coverage "
                  "| 95% interval coverage |", "|---|---|---|---|---|---|---|---|"]
        for r in scores["results"]:
            lines.append(f"| {VIRUS_NAMES[r['virus']]} | {r['horizon']} | {r['n']} | {len(r['target_weeks'])} "
                         f"| {r['model_mae']:.1f} | {r['b1_mae']:.1f} | {r['coverage80']:.2f} | {r['coverage95']:.2f} |")
        lines += ["", "With only a few target weeks these numbers move a lot from week to week: states in the same "
                  "week share the same epidemic.", ""]
    lines += [f"## Newest forecast, from data through {origin}", "",
              "Sum of the state medians, admissions per week.", "",
              "| Virus | Last reported week | " + " | ".join(
                  str((latest["origin_week"].iloc[0] + pd.Timedelta(weeks=h)).date()) for h in HORIZONS) + " |",
              "|---|---|" + "---|" * len(HORIZONS)]
    for virus, g in latest.groupby("virus", sort=True):
        total = g.groupby("horizon")["forecast"].sum()
        last = g[g["horizon"] == g["horizon"].min()]["last_value"].sum()
        lines.append(f"| {VIRUS_NAMES[virus]} | {last:,.0f} | " + " | ".join(
            f"{total[h]:,.0f}" if h in total else "" for h in HORIZONS) + " |")
    return "\n".join(lines) + "\n"


def run(df: pd.DataFrame, log_dir: Path = LOG_DIR, reports: Path = REPORTS, live_md: Path = ROOT / "LIVE.md",
        today: str | None = None) -> bool:
    """Returns False, and writes nothing, when CDC has not published a new week since the last run."""
    offsets = live_offsets(json.loads((REPORTS / "calibration.json").read_text()))
    scores = round_floats(score_log(df, log_dir))
    week = df["week"].max().date().isoformat()
    if (log_dir / f"forecast_origin_{week}.csv").exists():
        return False
    latest = all_latest(df, offsets, ("covid", "flu", "rsv"))
    log_forecasts(latest, log_dir)
    scores["logged_origins"] += 1
    (reports / "live_scores.json").write_text(json.dumps(scores, indent=2))
    live_md.write_text(track_record(scores, latest, today or date.today().isoformat()))
    return True


if __name__ == "__main__":
    download()
    print("new forecasts saved" if run(load_tidy(latest_raw_file())) else "no new week from CDC yet")
