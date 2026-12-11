# Palmer Penguins ETL pipeline
FROM python:3.12-slim

# Links the published GHCR image back to the GitHub repository
LABEL org.opencontainers.image.source="https://github.com/lukecrater/penguins-etl"
LABEL org.opencontainers.image.description="Containerized ETL pipeline for the Palmer Penguins dataset"
LABEL org.opencontainers.image.licenses="MIT"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ETL_INPUT_PATH=data/penguins.csv \
    ETL_OUTPUT_DIR=output

WORKDIR /app

# Install dependencies first so this layer is cached between code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pipeline code, tests, sample data and expected output
COPY etl/ etl/
COPY tests/ tests/
COPY data/ data/
COPY expected_output/ expected_output/
COPY pytest.ini .

# Results are written here; mount a host folder at /app/output to keep them
VOLUME ["/app/output"]

# Default: run the whole pipeline. Override with "pytest" to run the tests.
CMD ["python", "-m", "etl.pipeline"]
