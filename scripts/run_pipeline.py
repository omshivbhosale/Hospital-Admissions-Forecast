"""Full pipeline: download -> clean -> baseline report -> dashboard tables."""

from src.backtest import write_baseline_report
from src.clean import load_tidy
from src.data import RAW_DIR, download
from src.export import export_validation
from src.forecast import export_latest


def main(skip_download: bool = False) -> None:
    if not skip_download:
        download(RAW_DIR)

    df = load_tidy()
    write_baseline_report(df)
    export_validation(df)
    export_latest(df)
    print("pipeline done")


if __name__ == "__main__":
    import sys
    main(skip_download="--skip-download" in sys.argv)