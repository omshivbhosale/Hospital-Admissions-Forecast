"""Turn the raw CDC rows into one tidy table: one row per jurisdiction and week."""

import json
from pathlib import Path

import pandas as pd

from src.data import RAW_DIR

TARGETS = {
    "covid": "totalconfc19newadm",
    "flu": "totalconfflunewadm",
    "rsv": "totalconfrsvnewadm",
}
GAP_START = pd.Timestamp("2024-05-01")
GAP_END = pd.Timestamp("2024-10-31")


def latest_raw_file(raw_dir: Path = RAW_DIR) -> Path:
    files = sorted(raw_dir.glob("hrd_metrics_*.json"))
    if not files:
        raise FileNotFoundError(f"No raw files in {raw_dir}; run python -m src.data first")
    return files[-1]


def clean(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    out = pd.DataFrame({
        "jurisdiction": df["jurisdiction"],
        "week": pd.to_datetime(df["weekendingdate"]),
    })
    for name, col in TARGETS.items():
        out[name] = pd.to_numeric(df[col], errors="coerce")
    out["pct_hospitals_reporting"] = pd.to_numeric(df["totalconfc19newadmperchosprep"], errors="coerce")
    out["season"] = df["respseason"]
    out["in_reporting_gap"] = out["week"].between(GAP_START, GAP_END)

    if out.duplicated(["jurisdiction", "week"]).any():
        raise ValueError("duplicate jurisdiction-week rows in raw data")

    return out.sort_values(["jurisdiction", "week"]).reset_index(drop=True)


def load_tidy(path: Path | None = None) -> pd.DataFrame:
    path = path or latest_raw_file()
    with open(path) as f:
        return clean(json.load(f))