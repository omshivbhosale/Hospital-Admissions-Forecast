"""Download the CDC weekly hospital respiratory dataset (NHSN) from data.cdc.gov."""

import json
from datetime import date
from pathlib import Path

import requests

DATASET_URL = "https://data.cdc.gov/resource/ua7e-t2fy.json"
PAGE_SIZE = 50_000
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"

def fetch_all_rows() -> list[dict]:
    """Page through the Socrata API until it returns an empty page."""
    rows: list[dict] = []
    offset = 0
    while True:
        params = {"$limit": PAGE_SIZE, "$offset": offset, "$order": ":id"}
        response = requests.get(DATASET_URL, params=params, timeout=60)
        response.raise_for_status()
        page = response.json()
        if not page:
            break
        rows.extend(page)
        offset += PAGE_SIZE
    return rows


def download(raw_dir: Path = RAW_DIR) -> Path:
    """Save every row to data/raw/ with today's date in the filename."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    rows = fetch_all_rows()
    out_path = raw_dir / f"hrd_metrics_{date.today().isoformat()}.json"
    out_path.write_text(json.dumps(rows))
    print(f"Saved {len(rows)} rows to {out_path}")
    return out_path


if __name__ == "__main__":
    download()