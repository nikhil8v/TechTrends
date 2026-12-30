"""Downloads star history from GitHub without changing it."""

import logging
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any

from tech_trends.github_client import BadTokenError, GitHubClient, GitHubError
from tech_trends.repo_list import TrackedRepo

logger = logging.getLogger(__name__)

WEEKS_PER_PAGE = 30
PAGES_BY_MODE = {"daily": 1, "backfill": 2}

# Most of the time is spent waiting for GitHub, so we download a few repositories at once.
# This stays well below GitHub's limits of 100 at once and 900 a minute.
DOWNLOADS_AT_ONCE = 4


def fetch_star_history(
    client: GitHubClient, repos: list[TrackedRepo], pages: int, run_started_at: datetime
) -> Iterator[dict[str, Any]]:
    """Yield one record for each repository, including the ones that failed."""
    with ThreadPoolExecutor(max_workers=DOWNLOADS_AT_ONCE) as pool:
        records = pool.map(
            lambda repo: fetch_repository(client, repo, pages, run_started_at), repos
        )
        for number, record in enumerate(records, start=1):
            if number % 200 == 0:
                logger.info("Fetched %d of %d repositories", number, len(repos))
            yield record


def fetch_repository(
    client: GitHubClient, repo: TrackedRepo, pages: int, run_started_at: datetime
) -> dict[str, Any]:
    """Return the repository's weeks as GitHub sent them, or the reason it failed."""
    # We ask by ID because it stays the same when a repository is renamed.
    path = f"/repositories/{repo.repo_id}/stargazers/history"
    weeks: list[dict[str, Any]] = []
    error_message = None
    try:
        for page in range(1, pages + 1):
            page_of_weeks = client.get_json(path, params={"page": page})
            weeks.extend(page_of_weeks)
            if len(page_of_weeks) < WEEKS_PER_PAGE:
                break  # a newer repository has no more history
    except BadTokenError:
        raise
    except GitHubError as error:
        logger.warning("Could not fetch %s: %s", repo.full_name, error)
        weeks = []
        error_message = str(error)
    return {
        "repo_id": repo.repo_id,
        "full_name": repo.full_name,
        "run_started_at": run_started_at.isoformat(),
        "error": error_message,
        "weeks": weeks,
    }
