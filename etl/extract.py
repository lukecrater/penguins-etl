"""Extract stage: read the raw penguins CSV into a DataFrame."""

from pathlib import Path

import pandas as pd

# Columns the rest of the pipeline relies on.
REQUIRED_COLUMNS = [
    "species",
    "island",
    "bill_length_mm",
    "bill_depth_mm",
    "flipper_length_mm",
    "body_mass_g",
    "sex",
    "year",
]

# Spellings of "missing" used by the source file.
MISSING_MARKERS = ["NA", "N/A", "", "null"]


def extract(path: str | Path) -> pd.DataFrame:
    """Read the penguins CSV at ``path``.

    Every column is read as text so that the transform stage can decide
    what counts as invalid (for example "heavy" in a numeric column)
    instead of pandas silently guessing types.

    Raises:
        FileNotFoundError: if the file does not exist.
        ValueError: if a required column is missing.
    """
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Input file not found: {path}")

    df = pd.read_csv(path, dtype=str, na_values=MISSING_MARKERS, keep_default_na=False)
    df.columns = [col.strip().lower() for col in df.columns]

    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Input is missing required columns: {missing}")

    return df[REQUIRED_COLUMNS].astype(object)
