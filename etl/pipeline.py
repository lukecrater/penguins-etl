"""Run the full pipeline: python -m etl.pipeline [--input ...] [--output-dir ...]"""

import argparse
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from etl.extract import extract
from etl.load import load, save_metrics
from etl.transform import transform

DEFAULT_INPUT = os.getenv("ETL_INPUT_PATH", "data/penguins.csv")
DEFAULT_OUTPUT_DIR = os.getenv("ETL_OUTPUT_DIR", "output")

log = logging.getLogger("etl")


def run_pipeline(input_path: str | Path, output_dir: str | Path) -> dict:
    """Extract, transform and load; return run metrics.

    Metrics are also written to <output_dir>/run_metrics.json.
    """
    start = time.perf_counter()

    raw = extract(input_path)
    log.info("Extracted %d rows from %s", len(raw), input_path)

    result = transform(raw)
    log.info(
        "Transformed: %d duplicates removed, %d rows rejected, %d valid rows",
        result.duplicates_removed, len(result.rejected), len(result.clean),
    )

    paths = load(result.summary, result.rejected, output_dir)
    log.info("Wrote %s and %s", paths["summary"], paths["rejected"])

    metrics = {
        "run_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "input_path": str(input_path),
        "records_read": len(raw),
        "duplicates_removed": result.duplicates_removed,
        "records_rejected": len(result.rejected),
        "rejection_reasons": result.rejected["rejection_reason"].value_counts().to_dict(),
        "records_valid": len(result.clean),
        "summary_rows_written": len(result.summary),
        "elapsed_seconds": round(time.perf_counter() - start, 4),
    }
    save_metrics(metrics, output_dir)
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Palmer Penguins ETL pipeline")
    parser.add_argument("--input", default=DEFAULT_INPUT, help="path to the penguins CSV")
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT_DIR, help="where results are written")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    metrics = run_pipeline(args.input, args.output_dir)

    print("\n=== Run metrics ===")
    for key, value in metrics.items():
        print(f"{key:>22}: {value}")


if __name__ == "__main__":
    main()
