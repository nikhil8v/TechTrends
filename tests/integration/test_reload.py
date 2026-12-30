from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tech_trends import cli
from tech_trends.storage import LocalStorage
from tech_trends.warehouse import DuckDBWarehouse


def save_raw_file(folder: Path, age_days: int) -> None:
    """Save the demo sample's first tracked repository as if it was fetched days ago."""
    record = LocalStorage(Path("sample_data")).read("demo")[0]
    fetched_at = datetime.now(UTC) - timedelta(days=age_days)
    record["run_started_at"] = fetched_at.isoformat()
    # Move the weeks forward in time so that the newest one contains the fetch.
    days_since_sunday = (fetched_at.weekday() + 1) % 7
    sunday = datetime(fetched_at.year, fetched_at.month, fetched_at.day, tzinfo=UTC)
    newest = int((sunday - timedelta(days=days_since_sunday)).timestamp())
    for number, week in enumerate(record["weeks"]):
        week["week"] = newest - number * 7 * 24 * 60 * 60
        week["days"] = [5] * 7
    LocalStorage(folder).write("old", [record])


@pytest.fixture
def database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr("tech_trends.storage.RAW_FOLDER", tmp_path)
    monkeypatch.setattr("tech_trends.warehouse.WAREHOUSE_FILE", tmp_path / "test.duckdb")
    return tmp_path / "test.duckdb"


def test_recent_raw_file_can_be_published_again(database: Path) -> None:
    save_raw_file(database.parent, age_days=0)

    cli.main(["reload", "old"])

    with DuckDBWarehouse(database) as warehouse:
        assert warehouse.query("SELECT COUNT(*) AS days FROM trend_daily")[0]["days"] > 0


def test_old_raw_file_is_refused(database: Path) -> None:
    save_raw_file(database.parent, age_days=5)

    with pytest.raises(SystemExit, match="7 days old"):
        cli.main(["reload", "old"])
