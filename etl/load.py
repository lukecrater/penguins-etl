"""Load stage: write results to the (host-mounted) output directory."""

import json
from pathlib import Path

import pandas as pd

SUMMARY_FILE = "penguin_summary.csv"
REJECTED_FILE = "rejected_rows.csv"
METRICS_FILE = "run_metrics.json"


def load(summary: pd.DataFrame, rejected: pd.DataFrame, output_dir: str | Path) -> dict[str, Path]:
    """Write the summary and the rejected rows as CSV files.

    The directory is created if needed. Returns the paths written.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    summary_path = output_dir / SUMMARY_FILE
    rejected_path = output_dir / REJECTED_FILE
    summary.to_csv(summary_path, index=False)
    rejected.to_csv(rejected_path, index=False)
    return {"summary": summary_path, "rejected": rejected_path}


def save_metrics(metrics: dict, output_dir: str | Path) -> Path:
    """Write run metrics as pretty-printed JSON."""
    path = Path(output_dir) / METRICS_FILE
    path.write_text(json.dumps(metrics, indent=2) + "\n")
    return path
