"""Check the real list in config/ that the pipeline uses."""

import csv
from collections import Counter
from pathlib import Path

from tech_trends.repo_list import read_languages, read_tools

CONFIG = Path(__file__).parents[2] / "config"


def read_rows() -> list[dict[str, str]]:
    with (CONFIG / "tracked_repos_v1.csv").open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def test_no_duplicate_ids_or_names() -> None:
    rows = read_rows()

    assert len({row["repo_id"] for row in rows}) == len(rows)
    assert len({row["full_name"].lower() for row in rows}) == len(rows)


def test_every_language_has_100_repositories() -> None:
    counts = Counter(row["language"] for row in read_rows() if row["language"])

    assert counts == dict.fromkeys(read_languages(CONFIG / "languages.yaml"), 100)


def test_every_tool_is_listed_with_its_category() -> None:
    listed = {
        row["full_name"].lower(): row["tool_category"]
        for row in read_rows()
        if row["tool_category"]
    }
    expected = read_tools(CONFIG / "tools.yaml")

    assert listed == {name.lower(): category for name, category in expected.items()}
