"""Run the dashboard page without a browser."""

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from tech_trends.warehouse import DuckDBWarehouse

APP = Path(__file__).parents[2] / "dashboard" / "app.py"


@pytest.fixture
def database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "test.duckdb"
    monkeypatch.setattr("tech_trends.warehouse.WAREHOUSE_FILE", path)
    st.cache_data.clear()
    return path


def fill(path: Path, newest_day: date) -> None:
    """Save two languages and two tools. Zig has too few stars to be ranked."""
    trends = [
        ("language", "Python", "", 900, 600, 1.5),
        ("language", "Go", "", 100, 200, 0.5),
        ("language", "Zig", "", 90, 30, None),
        ("tool", "a/web", "Backend", 80, 80, 1.0),
        ("tool", "b/test", "Testing", 60, 80, 0.75),
    ]
    columns = ["trend_date", "kind", "name", "tool_category", "stars_added"]
    columns += ["stars_28d", "stars_prev_28d", "momentum"]
    run_columns = ["run_id", "started_at", "finished_at", "code_version", "status"]
    now = datetime(2026, 12, 30, 6, 30, tzinfo=UTC).replace(tzinfo=None)
    with DuckDBWarehouse(path) as warehouse:
        warehouse.replace_rows(
            "trend_daily",
            columns,
            (
                (newest_day - timedelta(days=age), kind, name, category, 5, *numbers)
                for age in range(3)
                for kind, name, category, *numbers in trends
            ),
        )
        warehouse.replace_rows("pipeline_runs", run_columns, [("r", now, now, "x", "succeeded")])


def open_page() -> AppTest:
    page = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not page.exception
    return page


def test_languages_are_ranked_by_momentum(database: Path) -> None:
    fill(database, datetime.now(UTC).date() - timedelta(days=2))
    page = open_page()

    table = page.dataframe[0].value

    assert table["Language"].to_list() == ["Python", "Go", "Zig"]
    assert table["Rank"].fillna(0).to_list() == [1, 2, 0]
    assert not page.warning
    assert "30 December 2026, 06:30 UTC" in page.caption[0].value


def test_choosing_a_category_ranks_only_its_tools(database: Path) -> None:
    fill(database, datetime.now(UTC).date() - timedelta(days=2))
    page = open_page()
    assert page.dataframe[1].value["Tool"].to_list() == ["a/web", "b/test"]

    category = next(box for box in page.selectbox if box.label == "Category")
    category.select("Testing").run()

    assert not page.exception
    assert page.dataframe[1].value["Tool"].to_list() == ["b/test"]
    assert page.dataframe[1].value["Rank"].to_list() == [1]


def test_old_data_shows_a_warning(database: Path) -> None:
    fill(database, datetime.now(UTC).date() - timedelta(days=4))

    assert "4 days old" in open_page().warning[0].value


def test_missing_results_show_what_to_run(database: Path) -> None:
    with DuckDBWarehouse(database):
        pass  # creates empty tables

    assert "make demo" in open_page().info[0].value
