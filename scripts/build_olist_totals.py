"""Write the Olist totals file for review.

Run it after ``python src/run_platform_pipeline.py --steps build``. The dashboard
ignores the file until its SHA-256 is authorized.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.olist_totals import TOTALS_PATH, build_totals, totals_bytes  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", type=Path,
        default=ROOT / "data/curated/analytics/fact_orders_enriched.parquet",
    )
    parser.add_argument("--output", type=Path, default=ROOT / TOTALS_PATH)
    args = parser.parse_args()
    content = totals_bytes(build_totals(pd.read_parquet(args.input)))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(content)
    print(f"{hashlib.sha256(content).hexdigest()}  {args.output}")


if __name__ == "__main__":
    main()
