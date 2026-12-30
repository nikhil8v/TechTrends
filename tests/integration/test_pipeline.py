"""Run load, check and publish on a real DuckDB file."""

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from tech_trends.checks import ChecksFailedError
from tech_trends.pipeline import process_run
from tech_trends.repo_list import TrackedRepo
from tech_trends.warehouse import DuckDBWarehouse, WarehouseError

STARTED_AT = datetime(2026, 12, 30, 6, tzinfo=UTC)
NEWEST_DAY = date(2026, 12, 28)
FIRST_SUNDAY = date(2026, 10, 25)  # ten weeks, ending in the unfinished week


@pytest.fixture
def warehouse(tmp_path: Path) -> Iterator[DuckDBWarehouse]:
    with DuckDBWarehouse(tmp_path / "test.duckdb") as warehouse:
        yield warehouse


def tracked(repo_id: int, language: str = "Python", tool_category: str = "") -> TrackedRepo:
    return TrackedRepo(repo_id, f"owner/{repo_id}", language, tool_category, 1)


def record(repo_id: int, last_28: int = 3, previous_28: int = 2) -> dict[str, Any]:
    """Return ten weeks with these stars a day in the last 28 days and the 28 before."""
    weeks = []
    for week in range(10):
        sunday = FIRST_SUNDAY + timedelta(weeks=week)
        days = []
        for number in range(7):
            age = (NEWEST_DAY - (sunday + timedelta(days=number))).days
            if age < 0:
                days.append(0)  # an unfinished day
            elif age < 28:
                days.append(last_28)
            else:
                days.append(previous_28 if age < 56 else 0)
        start = datetime(sunday.year, sunday.month, sunday.day, tzinfo=UTC)
        weeks.append({"week": int(start.timestamp()), "total": sum(days), "days": days})
    return {
        "repo_id": repo_id,
        "full_name": f"owner/{repo_id}",
        "run_started_at": STARTED_AT.isoformat(),
        "error": None,
        "weeks": weeks[::-1],
    }


def failed_record(repo_id: int) -> dict[str, Any]:
    return record(repo_id) | {"error": "GitHub returned 404", "weeks": []}


def run(
    warehouse: DuckDBWarehouse,
    records: list[dict[str, Any]],
    repos: list[TrackedRepo] | None = None,
    run_id: str = "run-1",
    started_at: datetime = STARTED_AT,
) -> None:
    repos = repos or [tracked(item["repo_id"]) for item in records]
    process_run(warehouse, run_id, started_at, repos, lambda: records)


def read(warehouse: DuckDBWarehouse, table: str) -> list[dict[str, Any]]:
    return warehouse.query(f"SELECT * FROM {table} ORDER BY ALL")


def newest_trend(warehouse: DuckDBWarehouse, name: str) -> dict[str, Any]:
    rows = [row for row in read(warehouse, "trend_daily") if row["name"] == name]
    return max(rows, key=lambda row: row["trend_date"])


def test_momentum_matches_a_calculation_by_hand(warehouse: DuckDBWarehouse) -> None:
    # Repository 1: 3 stars a day for 28 days = 84, after 2 a day for 28 days = 56.
    # Repository 2: 6 a day = 168, after 2 a day = 56.
    # Python: (84 + 168) / (56 + 56) = 252 / 112 = 2.25
    run(warehouse, [record(1), record(2, last_28=6)])

    trend = newest_trend(warehouse, "Python")

    assert trend["trend_date"] == NEWEST_DAY
    assert trend["stars_added"] == 9
    assert (trend["stars_28d"], trend["stars_prev_28d"]) == (252, 112)
    assert trend["momentum"] == 2.25


def test_too_few_earlier_stars_leaves_momentum_empty(warehouse: DuckDBWarehouse) -> None:
    run(warehouse, [record(1, last_28=9, previous_28=1)])

    trend = newest_trend(warehouse, "Python")

    assert trend["stars_prev_28d"] == 28
    assert trend["momentum"] is None


def test_totals_are_empty_until_there_are_enough_days(warehouse: DuckDBWarehouse) -> None:
    run(warehouse, [record(1)])

    trends = read(warehouse, "trend_daily")

    assert [row["stars_28d"] is None for row in trends].count(True) == 27
    assert [row["stars_prev_28d"] is None for row in trends].count(True) == 55


def test_tool_in_a_top_100_counts_in_both(warehouse: DuckDBWarehouse) -> None:
    repos = [tracked(1, "Python", "Backend"), tracked(2, "", "Testing")]
    run(warehouse, [record(1), record(2)], repos)

    kinds = {
        (row["kind"], row["name"], row["tool_category"] or "")
        for row in read(warehouse, "trend_daily")
    }

    assert kinds == {
        ("language", "Python", ""),
        ("tool", "owner/1", "Backend"),
        ("tool", "owner/2", "Testing"),
    }


def test_loading_the_same_file_twice_changes_nothing(warehouse: DuckDBWarehouse) -> None:
    run(warehouse, [record(1), record(2)])
    before = read(warehouse, "repo_stars_daily"), read(warehouse, "trend_daily")

    run(warehouse, [record(1), record(2)])

    assert (read(warehouse, "repo_stars_daily"), read(warehouse, "trend_daily")) == before
    assert len(before[0]) == 2 * 65


def test_removed_stars_correct_past_days(warehouse: DuckDBWarehouse) -> None:
    run(warehouse, [record(1, last_28=5)])
    run(warehouse, [record(1, last_28=4)], run_id="run-2")

    assert newest_trend(warehouse, "Python")["stars_28d"] == 4 * 28


def repeated_day() -> list[dict[str, Any]]:
    bad = record(1)
    bad["weeks"].append(bad["weeks"][-1])
    return [bad]


def negative_day() -> list[dict[str, Any]]:
    bad = record(1)
    bad["weeks"][3]["days"][0] = -1
    return [bad]


def quiet_newest_day() -> list[dict[str, Any]]:
    bad = record(1, last_28=10)
    bad["weeks"][0]["days"][1] = 4  # Monday 28 December, against an average of about 10
    return [bad]


@pytest.mark.parametrize(
    ("records", "started_at", "reason"),
    [
        (
            [record(n) for n in range(1, 98)] + [failed_record(n) for n in (98, 99, 100)],
            STARTED_AT,
            "only 97 of 100",
        ),
        (repeated_day(), STARTED_AT, "repeated or negative"),
        (negative_day(), STARTED_AT, "repeated or negative"),
        ([record(1)], STARTED_AT + timedelta(days=2), "4 days old"),
        (quiet_newest_day(), STARTED_AT, "newest day has 4 stars"),
        ([], STARTED_AT, "no complete days"),
    ],
)
def test_bad_data_leaves_the_old_results_in_place(
    warehouse: DuckDBWarehouse, records: list[dict[str, Any]], started_at: datetime, reason: str
) -> None:
    run(warehouse, [record(1)])
    before = read(warehouse, "trend_daily")

    with pytest.raises(ChecksFailedError, match=reason):
        run(warehouse, records, [tracked(1)], run_id="run-2", started_at=started_at)

    assert read(warehouse, "trend_daily") == before
    assert [row["status"] for row in read(warehouse, "pipeline_runs")] == ["succeeded", "failed"]


def test_two_failures_in_100_can_still_publish(warehouse: DuckDBWarehouse) -> None:
    records = [record(n) for n in range(1, 99)] + [failed_record(99), failed_record(100)]
    run(warehouse, records)

    saved = read(warehouse, "pipeline_runs")[0]
    assert saved["status"] == "succeeded"
    assert (saved["repos_expected"], saved["repos_loaded"], saved["rows_rejected"]) == (100, 98, 0)
    assert saved["started_at"] == STARTED_AT.replace(tzinfo=None)


def test_crash_while_publishing_keeps_the_old_results(
    warehouse: DuckDBWarehouse, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run(warehouse, [record(1)])
    before = read(warehouse, "trend_daily")
    sql = "BEGIN TRANSACTION; DELETE FROM trend_daily WHERE TRUE; SELECT missing FROM nowhere;"
    (tmp_path / "broken.sql").write_text(sql, encoding="utf-8")
    monkeypatch.setattr("tech_trends.warehouse.SQL_FOLDER", tmp_path)

    with pytest.raises(WarehouseError, match="nowhere"):
        warehouse.run_file("broken")

    assert read(warehouse, "trend_daily") == before
