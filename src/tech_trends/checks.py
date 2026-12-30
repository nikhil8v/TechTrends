"""Decides whether a run's data is good enough to publish."""

from datetime import date
from typing import Any

from tech_trends.load import LoadResult

MINIMUM_SHARE_LOADED = 0.98
MAXIMUM_AGE_DAYS = 3
MINIMUM_SHARE_OF_AVERAGE = 0.5


class ChecksFailedError(Exception):
    """The data must not be published."""


def find_problems(result: LoadResult, newest_days: list[dict[str, Any]], today: date) -> list[str]:
    """Return every reason not to publish. An empty list means the data is good.

    newest_days has the total stars for the newest day and the 28 before it, newest first.
    """
    problems = []
    if result.repos_loaded < MINIMUM_SHARE_LOADED * result.repos_expected:
        problems.append(f"only {result.repos_loaded} of {result.repos_expected} repos loaded")
    if result.rows_rejected > 0:
        problems.append(f"{result.rows_rejected} rows were repeated or negative")
    if not newest_days:
        problems.append("there are no complete days")
        return problems

    newest, *earlier = newest_days
    age = (today - newest["star_date"]).days
    if age > MAXIMUM_AGE_DAYS:
        problems.append(f"the newest complete day is {age} days old")
    if earlier:
        average = sum(day["stars"] for day in earlier) / len(earlier)
        if newest["stars"] < MINIMUM_SHARE_OF_AVERAGE * average:
            problems.append(f"the newest day has {newest['stars']} stars, against {average:.0f}")
    return problems
