"""Turns raw star history into one row per repository and day."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

from tech_trends.warehouse import Warehouse


@dataclass
class LoadResult:
    repos_expected: int = 0
    repos_loaded: int = 0
    rows_rejected: int = 0


def is_complete(day: date, run_started_at: datetime) -> bool:
    """A day is complete once 24 hours have passed since it ended in UTC.

    GitHub's days may not match UTC, so the day could still be going on when UTC's has ended.
    We use the time the run started, so every repository in a run ends on the same day.
    """
    day_ended_at = datetime(day.year, day.month, day.day, tzinfo=UTC) + timedelta(days=1)
    return run_started_at >= day_ended_at + timedelta(hours=24)


def read_complete_days(
    weeks: list[dict[str, Any]], run_started_at: datetime
) -> list[tuple[date, int]]:
    """Return the date and stars of each complete day. Unfinished days can read as zero."""
    days = []
    for week in weeks:
        sunday = datetime.fromtimestamp(week["week"], UTC).date()
        for day_number, stars in enumerate(week["days"]):
            day = sunday + timedelta(days=day_number)
            if is_complete(day, run_started_at):
                days.append((day, stars))
    return days


def load_stars(warehouse: Warehouse, run_id: str, records: Iterable[dict[str, Any]]) -> LoadResult:
    """Merge a run's records into repo_stars_daily, unless any row is unusable."""
    result = LoadResult()
    rows: dict[tuple[int, date], int] = {}
    for record in records:
        result.repos_expected += 1
        run_started_at = datetime.fromisoformat(record["run_started_at"])
        days = read_complete_days(record["weeks"], run_started_at)
        if days:
            result.repos_loaded += 1
        for star_date, stars in days:
            key = (record["repo_id"], star_date)
            if key in rows or stars < 0:
                result.rows_rejected += 1
            else:
                rows[key] = stars

    # The checks stop this run from publishing, so don't store any of its rows either.
    if result.rows_rejected == 0:
        warehouse.replace_rows(
            "repo_stars_staging",
            ["repo_id", "star_date", "stars_added", "run_id"],
            ((repo_id, day, stars, run_id) for (repo_id, day), stars in rows.items()),
        )
        warehouse.run_file("merge_stars")
    return result
