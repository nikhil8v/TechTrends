"""Runs the steps in order and records how the run went."""

import logging
from collections.abc import Callable
from dataclasses import asdict, astuple, fields
from datetime import UTC, datetime
from typing import Any

from tech_trends.checks import ChecksFailedError, find_problems
from tech_trends.load import LoadResult, load_stars
from tech_trends.publish import publish_trends
from tech_trends.repo_list import TrackedRepo
from tech_trends.settings import read_code_version
from tech_trends.warehouse import Warehouse

logger = logging.getLogger(__name__)


def process_run(
    warehouse: Warehouse,
    run_id: str,
    started_at: datetime,
    repos: list[TrackedRepo],
    fetch: Callable[[], list[dict[str, Any]]],
) -> LoadResult:
    """Fetch, load, check and publish. A failure leaves the previous results in place."""
    warehouse.run_file(
        "start_run",
        {"run_id": run_id, "started_at": started_at, "code_version": read_code_version()},
    )
    result = LoadResult()
    status = "failed"
    try:
        records = fetch()

        logger.info("Loading")
        columns = [field.name for field in fields(TrackedRepo)]
        warehouse.replace_rows("tracked_repos", columns, (astuple(repo) for repo in repos))
        result = load_stars(warehouse, run_id, records)

        logger.info("Checking")
        newest_days = warehouse.run_file("newest_day_totals", {"run_id": run_id})
        problems = find_problems(result, newest_days, started_at.date())
        if problems:
            raise ChecksFailedError("Nothing was published: " + "; ".join(problems))

        logger.info("Publishing")
        publish_trends(warehouse, repos[0].list_version)
        status = "succeeded"
        return result
    finally:
        finished = {"run_id": run_id, "finished_at": datetime.now(UTC), "status": status}
        warehouse.run_file("finish_run", finished | asdict(result))
