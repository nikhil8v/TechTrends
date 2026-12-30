"""Check the facts in docs/source-notes.md against the saved GitHub responses."""

import json
from pathlib import Path
from typing import Any

import pytest

FIXTURES = Path(__file__).parents[1] / "fixtures" / "phase0"
SECONDS_IN_A_WEEK = 7 * 24 * 60 * 60


def read_fixture(name: str) -> Any:  # noqa: ANN401 - JSON can hold any type
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("pages", "count_file"),
    [
        (["small_history_p1", "small_history_p2"], "small_count"),
        (["new_history_p1"], "new_count"),
    ],
)
def test_daily_stars_add_up_to_current_count(pages: list[str], count_file: str) -> None:
    daily_stars = [stars for page in pages for week in read_fixture(page) for stars in week["days"]]

    assert sum(daily_stars) == read_fixture(count_file)["count"]


def test_weeks_are_newest_first_without_gaps_across_pages() -> None:
    weeks = read_fixture("small_history_p1") + read_fixture("small_history_p2")
    starts = [week["week"] for week in weeks]

    assert starts == [starts[0] - number * SECONDS_IN_A_WEEK for number in range(len(starts))]


def test_page_past_the_end_is_empty() -> None:
    assert read_fixture("small_history_p3") == []
