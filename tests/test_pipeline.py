"""Automated tests for the Palmer Penguins ETL pipeline.

Fixture: tests/fixtures/penguins_sample.csv has 9 rows —
  * 1 exact duplicate (second Adelie female row)
  * 3 invalid rows: body_mass_g missing ("NA"), non-numeric ("heavy"), negative (-3650)
  * 1 valid row with missing sex (should become "unknown")
After transformation, 5 valid penguins remain in 3 species/island groups.
"""

import json
from pathlib import Path

import pandas as pd
import pytest

from etl.extract import REQUIRED_COLUMNS, extract
from etl.load import METRICS_FILE, REJECTED_FILE, SUMMARY_FILE, load
from etl.pipeline import run_pipeline
from etl.transform import (
    SUMMARY_COLUMNS,
    add_body_mass_kg,
    convert_types,
    remove_duplicates,
    split_valid_invalid,
    transform,
)

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "tests" / "fixtures" / "penguins_sample.csv"


# 1. Extraction -------------------------------------------------------------

def test_extract_reads_all_rows_and_required_fields():
    """9 data rows in -> 9 records out, with exactly the 8 required columns."""
    df = extract(SAMPLE)
    assert len(df) == 9
    assert list(df.columns) == REQUIRED_COLUMNS
    assert df.loc[0, "species"] == "Adelie"
    assert df.loc[0, "body_mass_g"] == "3750"      # kept as raw text until transform
    assert pd.isna(df.loc[3, "body_mass_g"])       # "NA" is read as missing


def test_extract_rejects_file_missing_a_column(tmp_path):
    """A CSV without body_mass_g must raise a clear ValueError."""
    bad = tmp_path / "bad.csv"
    bad.write_text("species,island\nAdelie,Dream\n")
    with pytest.raises(ValueError, match="body_mass_g"):
        extract(bad)


# 2. Transformation ---------------------------------------------------------

def test_remove_duplicates_drops_exact_copy():
    """The repeated Adelie row is removed once; 8 unique rows remain."""
    deduped, removed = remove_duplicates(extract(SAMPLE))
    assert removed == 1
    assert len(deduped) == 8


def test_grams_converted_to_kilograms_and_types_cast():
    """3750 g -> 3.75 kg as a float; year -> integer 2007."""
    row = pd.DataFrame([{
        "species": "Adelie", "island": "Torgersen", "bill_length_mm": "39.1",
        "bill_depth_mm": "18.7", "flipper_length_mm": "181", "body_mass_g": "3750",
        "sex": "male", "year": "2007",
    }])
    out = add_body_mass_kg(convert_types(row))
    assert out.loc[0, "body_mass_kg"] == pytest.approx(3.75)
    assert out.loc[0, "flipper_length_mm"] == pytest.approx(181.0)
    assert out.loc[0, "year"] == 2007


def test_summary_values_by_species_and_island():
    """Adelie/Torgersen: 2 birds, mean (3.75 + 3.80) / 2 = 3.775 kg, flipper 183.5 mm."""
    summary = transform(extract(SAMPLE)).summary
    adelie = summary[(summary.species == "Adelie") & (summary.island == "Torgersen")].iloc[0]
    assert adelie.penguin_count == 2
    assert adelie.avg_body_mass_kg == pytest.approx(3.775)
    assert adelie.avg_flipper_length_mm == pytest.approx(183.5)
    assert adelie.avg_bill_length_mm == pytest.approx(39.3)


# 3. Invalid or missing data ------------------------------------------------

def test_invalid_body_mass_rows_are_rejected_with_reason():
    """Missing, non-numeric and negative body mass are each rejected with a reason."""
    deduped, _ = remove_duplicates(extract(SAMPLE))
    valid, rejected = split_valid_invalid(deduped)
    assert len(valid) == 5
    assert sorted(rejected["rejection_reason"]) == [
        "missing body_mass_g",
        "non-numeric body_mass_g",
        "non-positive body_mass_g",
    ]


def test_missing_sex_defaults_to_unknown():
    """The Chinstrap row with sex = NA is kept and labelled 'unknown'."""
    clean = transform(extract(SAMPLE)).clean
    chinstrap = clean[clean.species == "Chinstrap"]
    assert len(chinstrap) == 1
    assert chinstrap.iloc[0]["sex"] == "unknown"


# 4. Loading ----------------------------------------------------------------

def test_load_writes_expected_fields_and_values(tmp_path):
    """The summary CSV has the 6 summary columns and the values given to load()."""
    summary = pd.DataFrame([{
        "species": "Gentoo", "island": "Biscoe", "penguin_count": 2,
        "avg_body_mass_kg": 5.1, "avg_flipper_length_mm": 220.5, "avg_bill_length_mm": 48.1,
    }])
    rejected = pd.DataFrame(columns=REQUIRED_COLUMNS + ["rejection_reason"])
    paths = load(summary, rejected, tmp_path / "out")

    saved = pd.read_csv(paths["summary"])
    assert list(saved.columns) == SUMMARY_COLUMNS
    assert saved.loc[0, "species"] == "Gentoo"
    assert saved.loc[0, "avg_body_mass_kg"] == pytest.approx(5.1)
    assert (tmp_path / "out" / REJECTED_FILE).exists()


# 5. Complete pipeline ------------------------------------------------------

def test_full_pipeline_on_fixture_produces_expected_summary(tmp_path):
    """Extract -> transform -> load on the 9-row fixture gives exactly these 3 rows."""
    metrics = run_pipeline(SAMPLE, tmp_path)

    expected = pd.DataFrame({
        "species": ["Adelie", "Chinstrap", "Gentoo"],
        "island": ["Torgersen", "Dream", "Biscoe"],
        "penguin_count": [2, 1, 2],
        "avg_body_mass_kg": [3.775, 3.9, 5.1],
        "avg_flipper_length_mm": [183.5, 196.0, 220.5],
        "avg_bill_length_mm": [39.3, 50.0, 48.1],
    })
    actual = pd.read_csv(tmp_path / SUMMARY_FILE)
    pd.testing.assert_frame_equal(actual, expected, check_dtype=False)

    assert metrics["records_read"] == 9
    assert metrics["duplicates_removed"] == 1
    assert metrics["records_rejected"] == 3
    assert metrics["records_valid"] == 5
    saved_metrics = json.loads((tmp_path / METRICS_FILE).read_text())
    assert saved_metrics["summary_rows_written"] == 3


def test_full_sample_matches_committed_expected_output(tmp_path):
    """Running on data/penguins.csv reproduces expected_output/penguin_summary.csv."""
    run_pipeline(ROOT / "data" / "penguins.csv", tmp_path)
    actual = pd.read_csv(tmp_path / SUMMARY_FILE)
    expected = pd.read_csv(ROOT / "expected_output" / SUMMARY_FILE)
    pd.testing.assert_frame_equal(actual, expected)
