"""Run the full pipeline.

  python -m scripts.run_pipeline                    # download, validation season, live forecasts, tables
  python -m scripts.run_pipeline --skip-download    # reuse the latest file in data/raw/
  python -m scripts.run_pipeline --final            # also score the test season (see RESULTS.md)
"""

import argparse

from src.run import main

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--final", action="store_true", help="score the test season")
    parser.add_argument("--skip-download", action="store_true", help="reuse the latest raw file")
    args = parser.parse_args()
    main(final=args.final, skip_download=args.skip_download)
