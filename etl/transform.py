"""Transform stage: deduplicate, validate, convert types, and summarize."""

from dataclasses import dataclass

import pandas as pd

MEASUREMENT_COLUMNS = ["bill_length_mm", "bill_depth_mm", "flipper_length_mm", "body_mass_g"]
SUMMARY_COLUMNS = [
    "species",
    "island",
    "penguin_count",
    "avg_body_mass_kg",
    "avg_flipper_length_mm",
    "avg_bill_length_mm",
]


@dataclass
class TransformResult:
    """Everything the transform stage produces."""

    clean: pd.DataFrame      # valid, typed rows (one per penguin)
    summary: pd.DataFrame    # averages by species and island
    rejected: pd.DataFrame   # invalid rows plus a rejection_reason column
    duplicates_removed: int


def remove_duplicates(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Drop rows that are exact copies of an earlier row.

    Returns the deduplicated frame and the number of rows removed.
    """
    deduped = df.drop_duplicates(keep="first").reset_index(drop=True)
    return deduped, len(df) - len(deduped)


def _rejection_reason(row: pd.Series) -> str | None:
    """Return why a row is invalid, or None if it is valid."""
    if pd.isna(row["species"]) or pd.isna(row["island"]):
        return "missing species or island"
    mass = row["body_mass_g"]
    if pd.isna(mass):
        return "missing body_mass_g"
    mass_value = pd.to_numeric(str(mass).strip(), errors="coerce")
    if pd.isna(mass_value):
        return "non-numeric body_mass_g"
    if mass_value <= 0:
        return "non-positive body_mass_g"
    return None


def split_valid_invalid(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Separate valid rows from rejected rows.

    A row is rejected when species/island is missing or body_mass_g is
    missing, non-numeric, or not positive. Rejected rows keep their raw
    values and gain a ``rejection_reason`` column.
    """
    reasons = df.apply(_rejection_reason, axis=1)
    valid = df[reasons.isna()].reset_index(drop=True)
    rejected = df[reasons.notna()].copy()
    rejected["rejection_reason"] = reasons[reasons.notna()]
    return valid, rejected.reset_index(drop=True)


def convert_types(df: pd.DataFrame) -> pd.DataFrame:
    """Cast measurements to float and year to int; standardize text fields.

    Missing ``sex`` becomes "unknown". Optional measurements that are
    missing or unreadable become NaN and are skipped by the averages.
    """
    out = df.copy()
    for col in ["species", "island"]:
        out[col] = out[col].astype(str).str.strip()
    for col in MEASUREMENT_COLUMNS:
        out[col] = pd.to_numeric(out[col], errors="coerce").astype(float)
    out["year"] = pd.to_numeric(out["year"], errors="coerce").astype("Int64")
    out["sex"] = out["sex"].fillna("unknown").astype(str).str.strip().str.lower()
    return out


def add_body_mass_kg(df: pd.DataFrame) -> pd.DataFrame:
    """Add body_mass_kg = body_mass_g / 1000."""
    out = df.copy()
    out["body_mass_kg"] = out["body_mass_g"] / 1000
    return out


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    """Average body mass (kg), flipper length and bill length by species and island."""
    summary = (
        df.groupby(["species", "island"], as_index=False)
        .agg(
            penguin_count=("body_mass_kg", "size"),
            avg_body_mass_kg=("body_mass_kg", "mean"),
            avg_flipper_length_mm=("flipper_length_mm", "mean"),
            avg_bill_length_mm=("bill_length_mm", "mean"),
        )
        .sort_values(["species", "island"])
        .reset_index(drop=True)
    )
    summary["avg_body_mass_kg"] = summary["avg_body_mass_kg"].round(3)
    summary["avg_flipper_length_mm"] = summary["avg_flipper_length_mm"].round(1)
    summary["avg_bill_length_mm"] = summary["avg_bill_length_mm"].round(1)
    return summary[SUMMARY_COLUMNS]


def transform(raw: pd.DataFrame) -> TransformResult:
    """Run every transformation in order on the extracted data."""
    deduped, duplicates_removed = remove_duplicates(raw)
    valid, rejected = split_valid_invalid(deduped)
    clean = add_body_mass_kg(convert_types(valid))
    return TransformResult(
        clean=clean,
        summary=summarize(clean),
        rejected=rejected,
        duplicates_removed=duplicates_removed,
    )
