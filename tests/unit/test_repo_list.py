from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest

from tech_trends import repo_list
from tech_trends.github_client import GitHubClient, GitHubError


def repository(repo_id: int, name: str) -> dict[str, Any]:
    return {"id": repo_id, "full_name": name}


def make_client(answer: Callable[[str], tuple[list[dict[str, Any]], bool]]) -> GitHubClient:
    """Return a client whose searches get (items, incomplete) from a function of the query."""

    def handler(request: httpx.Request) -> httpx.Response:
        items, incomplete = answer(request.url.params["q"])
        return httpx.Response(200, json={"incomplete_results": incomplete, "items": items})

    return GitHubClient(transport=httpx.MockTransport(handler), sleep=lambda seconds: None)


def test_repository_that_is_both_gets_one_row(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(repo_list, "REPOS_PER_LANGUAGE", 2)

    def answer(query: str) -> tuple[list[dict[str, Any]], bool]:
        if query.startswith("repo:"):
            return [repository(1, "a/both"), repository(3, "c/tool")], False
        return [repository(1, "a/both"), repository(2, "b/language")], False

    tools = {"a/both": "Backend", "c/tool": "Testing"}
    repos = repo_list.build_repo_list(make_client(answer), ["Python"], tools, list_version=1)

    assert [(repo.repo_id, repo.language, repo.tool_category) for repo in repos] == [
        (1, "Python", "Backend"),
        (2, "Python", ""),
        (3, "", "Testing"),
    ]


def test_minimum_stars_is_lowered_for_a_small_language() -> None:
    queries: list[str] = []

    def answer(query: str) -> tuple[list[dict[str, Any]], bool]:
        queries.append(query)
        return ([repository(1, "a/a")] if "stars:>=1000" in query else []), False

    assert len(repo_list.find_top_repositories(make_client(answer), "Zig", 1)) == 1
    assert len(queries) == 2


def test_incomplete_search_is_rejected() -> None:
    client = make_client(lambda query: ([repository(1, "a/a")], True))

    with pytest.raises(GitHubError, match="incomplete"):
        repo_list.find_top_repositories(client, "Python", 1)


def test_missing_tool_is_named_in_the_error() -> None:
    client = make_client(lambda query: ([repository(1, "a/here")], False))

    with pytest.raises(GitHubError, match="b/gone"):
        repo_list.find_tools(client, ["A/Here", "b/gone"])


def test_limit_is_shared_between_languages_and_tools() -> None:
    def answer(query: str) -> tuple[list[dict[str, Any]], bool]:
        if query.startswith("repo:"):
            names = [word.removeprefix("repo:") for word in query.split() if "repo:" in word]
            return [repository(1000 + int(name[2:]), name) for name in names], False
        start = 0 if "Python" in query else 100
        return [repository(start + number, f"r/{start + number}") for number in range(100)], False

    tools = {f"t/{number}": "Testing" for number in range(50)}
    repos = repo_list.build_repo_list(make_client(answer), ["Python", "Go"], tools, 1, limit=10)

    assert len(repos) == 10
    assert sum(bool(repo.tool_category) for repo in repos) == 4


def test_tool_listed_twice_is_an_error(tmp_path: Path) -> None:
    path = tmp_path / "tools.yaml"
    path.write_text("tools:\n  One: [a/a]\n  Two: [a/a]\n", encoding="utf-8")

    with pytest.raises(ValueError, match="listed twice"):
        repo_list.read_tools(path)


def test_existing_version_is_never_reused(tmp_path: Path) -> None:
    assert repo_list.next_list_version(tmp_path) == 1

    repo_list.write_repo_list(repo_list.list_path(tmp_path, 1), [])

    assert repo_list.next_list_version(tmp_path) == 2
