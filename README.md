# Palmer Penguins ETL Pipeline 🐧

A containerized ETL pipeline that reads the Palmer Penguins CSV, cleans and validates it, and saves **average body mass, flipper length and bill length by species and island**. It also saves the rejected rows and run metrics. Everything runs in Docker, so you need nothing installed on the host except Docker.

## Architecture

![Architecture diagram](assets/architecture.png)

| Stage | File | What it does |
|---|---|---|
| **Extract** | `etl/extract.py` | Reads the CSV as text, treats `NA`/blank as missing, and checks that all 8 required columns exist |
| **Transform** | `etl/transform.py` | 1. Removes exact duplicate rows · 2. Rejects rows whose `body_mass_g` is missing, non-numeric or ≤ 0 (with a reason) · 3. Casts measurements to float and `year` to int; missing `sex` → `"unknown"` · 4. Adds `body_mass_kg = body_mass_g / 1000` · 5. Groups by species + island → count and averages |
| **Load** | `etl/load.py` | Writes CSVs and `run_metrics.json` to the output folder, which is mounted from the host |
| Orchestration | `etl/pipeline.py` | `run_pipeline()` calls each stage in order and records the metrics |

## Data source

- **Dataset:** Palmer Penguins, 344 penguins from 3 islands in the Palmer Archipelago, Antarctica
- **File:** `data/penguins.csv` (fixed copy committed to this repo, no account or API key needed)
- **Columns:** `species, island, bill_length_mm, bill_depth_mm, flipper_length_mm, body_mass_g, sex, year`
- **Downloaded from:** <https://github.com/allisonhorst/palmerpenguins> (`inst/extdata/penguins.csv`)

## Quick start

Run these from the repository root.

### 1. Build the image

```bash
docker build -t penguins-etl .
```

### 2. Run the complete pipeline on the sample data

**macOS / Linux**
```bash
docker run --rm -v "$(pwd)/data:/app/data:ro" -v "$(pwd)/output:/app/output" penguins-etl
```

**Windows PowerShell**
```powershell
docker run --rm -v "${PWD}/data:/app/data:ro" -v "${PWD}/output:/app/output" penguins-etl
```

### 3. Run all automated tests inside the container

```bash
docker run --rm penguins-etl pytest
```

pytest prints PASSED/FAILED for each test and exits with a non-zero status if any test fails.

### Run the published image without building (GHCR)

```bash
docker run --rm -v "$(pwd)/output:/app/output" ghcr.io/lukecrater/penguins-etl:v1.0.0
```

The sample data is built into the image, so this needs only the output mount.

## Output location

Results are written to **`./output/`** on the host (mounted at `/app/output` in the container). They stay there after the container exits.

| File | Contents |
|---|---|
| `output/penguin_summary.csv` | One row per species/island: `penguin_count`, `avg_body_mass_kg`, `avg_flipper_length_mm`, `avg_bill_length_mm` |
| `output/rejected_rows.csv` | Rows that failed validation, with a `rejection_reason` column |
| `output/run_metrics.json` | Records read, duplicates removed, rejected (by reason), valid, summary rows written, elapsed seconds |

### Expected result

The committed copy is `expected_output/penguin_summary.csv`. The test suite checks that the pipeline reproduces it exactly.

| species | island | penguin_count | avg_body_mass_kg | avg_flipper_length_mm | avg_bill_length_mm |
|---|---|---|---|---|---|
| Adelie | Biscoe | 44 | 3.71 | 188.8 | 39.0 |
| Adelie | Dream | 56 | 3.688 | 189.7 | 38.5 |
| Adelie | Torgersen | 51 | 3.706 | 191.2 | 39.0 |
| Chinstrap | Dream | 68 | 3.733 | 195.8 | 48.8 |
| Gentoo | Biscoe | 123 | 5.076 | 217.2 | 47.5 |

Console output from a run (metrics):

```
          records_read: 344
    duplicates_removed: 0
      records_rejected: 2
     rejection_reasons: {'missing body_mass_g': 2}
         records_valid: 342
  summary_rows_written: 5
       elapsed_seconds: 0.03
```

## Tests

`tests/test_pipeline.py` has 10 tests. Most use `tests/fixtures/penguins_sample.csv`, a 9-row file built on purpose with one duplicate, one missing mass, one non-numeric mass (`heavy`), one negative mass, and one missing `sex`.

| Required case | Test(s) |
|---|---|
| Extraction | `test_extract_reads_all_rows_and_required_fields`, `test_extract_rejects_file_missing_a_column` |
| Transformation | `test_remove_duplicates_drops_exact_copy`, `test_grams_converted_to_kilograms_and_types_cast`, `test_summary_values_by_species_and_island` |
| Invalid / missing data | `test_invalid_body_mass_rows_are_rejected_with_reason`, `test_missing_sex_defaults_to_unknown` |
| Loading | `test_load_writes_expected_fields_and_values` |
| Complete pipeline | `test_full_pipeline_on_fixture_produces_expected_summary`, `test_full_sample_matches_committed_expected_output` |

## Configuration

You don't need any configuration. To run on a different file, either:

- pass arguments: `docker run ... penguins-etl python -m etl.pipeline --input data/other.csv --output-dir output`
- or set environment variables (see `.env.example`): `ETL_INPUT_PATH`, `ETL_OUTPUT_DIR`, e.g. `docker run --env-file .env ...`

## Publishing to GHCR

`.github/workflows/publish.yml` builds the image, runs the tests inside it, and pushes `ghcr.io/lukecrater/penguins-etl:<tag>` and `:latest` whenever a version tag is pushed:

```bash
git tag v1.0.0
git push origin v1.0.0
```

After the first push, open the package on GitHub (**Packages → penguins-etl → Package settings**) and set visibility to **Public** so anyone can pull it.

Manual alternative:
```bash
echo $GITHUB_PAT | docker login ghcr.io -u lukecrater --password-stdin
docker tag penguins-etl ghcr.io/lukecrater/penguins-etl:v1.0.0
docker push ghcr.io/lukecrater/penguins-etl:v1.0.0
```

## Repository layout

```
.
├── Dockerfile
├── requirements.txt          # pandas, pytest (pinned)
├── pytest.ini
├── .env.example
├── etl/                      # extract.py, transform.py, load.py, pipeline.py
├── data/penguins.csv         # sample input
├── expected_output/          # expected penguin_summary.csv + rejected_rows.csv
├── output/                   # pipeline writes here (mounted from host)
├── tests/                    # test_pipeline.py + fixtures/penguins_sample.csv
├── assets/architecture.png   # diagram (SVG source alongside)
└── .github/workflows/publish.yml
```

## Credits

- **Data:** Gorman K.B., Williams T.D., Fraser W.R. (2014). *Ecological sexual dimorphism and environmental variability within a community of Antarctic penguins (genus Pygoscelis).* PLoS ONE 9(3): e90081. Collected at Palmer Station, Antarctica LTER.
- **Dataset package:** Horst A.M., Hill A.P., Gorman K.B. (2020). *palmerpenguins: Palmer Archipelago (Antarctica) penguin data.* R package, CC0 license. <https://allisonhorst.github.io/palmerpenguins/>
- **Libraries:** [pandas](https://pandas.pydata.org/) (BSD-3), [pytest](https://pytest.org/) (MIT)
- **Code:** © 2026 Luke Crater, MIT License (see `LICENSE`)
