"""Settings that the rest of the code reads."""

import os
from pathlib import Path

from dotenv import load_dotenv

CONFIG_FOLDER = Path("config")
DATA_FOLDER = Path("data")
RAW_FOLDER = DATA_FOLDER / "raw"
SQL_FOLDER = Path("sql")
WAREHOUSE_FILE = DATA_FOLDER / "warehouse.duckdb"
DEMO_WAREHOUSE_FILE = DATA_FOLDER / "demo.duckdb"
SAMPLE_FOLDER = Path("sample_data")
CLOUD_REGION = "us-central1"

# The version of the tracked repository list that the pipeline uses.
LIST_VERSION = 1


def read_raw_bucket() -> str | None:
    """Return the Cloud Storage bucket for raw files. It is only set in the cloud."""
    return os.environ.get("RAW_BUCKET") or None


def read_bigquery_dataset() -> str | None:
    """Return the BigQuery dataset. It is only set in the cloud."""
    return os.environ.get("BIGQUERY_DATASET") or None


def read_code_version() -> str:
    """Return the version of the code that is running. Deployment sets it in the cloud."""
    return os.environ.get("CODE_VERSION", "local")


def read_github_token() -> str | None:
    """Return the GitHub token from the environment or .env, or None if there isn't one."""
    load_dotenv(".env")
    # A token pasted into a terminal can end with a line break, which GitHub would reject.
    return os.environ.get("GITHUB_TOKEN", "").strip() or None
