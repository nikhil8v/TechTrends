import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest

from tech_trends.fetch import fetch_star_history
from tech_trends.github_client import BadTokenError, GitHubClient
from tech_trends.repo_list import TrackedRepo
from tech_trends.storage import LocalStorage

FIXTURES = Path(__file__).parents[1] / "fixtures" / "phase0"


def read_fixture(name: str) -> Any:  # noqa: ANN401 - JSON can hold any type
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def fetch(
    answer: Callable[[httpx.Request], httpx.Response], repo_ids: list[int], pages: int = 1
) -> list[dict[str, Any]]:
    transport = httpx.MockTransport(answer)
    client = GitHubClient(transport=transport, sleep=lambda seconds: None)
    repos = [TrackedRepo(repo_id, f"owner/{repo_id}", "Python", "", 1) for repo_id in repo_ids]
    return list(fetch_star_history(client, repos, pages, datetime(2026, 12, 30, tzinfo=UTC)))


def small_repository(request: httpx.Request) -> httpx.Response:
    page = request.url.params["page"]
    return httpx.Response(200, json=read_fixture(f"small_history_p{page}"))


def test_daily_reads_one_page_and_backfill_reads_two() -> None:
    assert len(fetch(small_repository, [1], pages=1)[0]["weeks"]) == 30
    assert len(fetch(small_repository, [1], pages=2)[0]["weeks"]) == 43


def test_backfill_stops_early_when_there_is_no_more_history() -> None:
    requests: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=read_fixture("new_history_p1"))

    assert len(fetch(answer, [1], pages=2)[0]["weeks"]) == 3
    assert len(requests) == 1


def test_missing_repository_is_recorded_and_the_rest_carry_on() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        if "/repositories/2/" in request.url.path:
            return httpx.Response(404, json=read_fixture("missing_history"))
        return small_repository(request)

    records = fetch(answer, [1, 2, 3])

    assert [record["repo_id"] for record in records] == [1, 2, 3]
    assert [record["error"] is None for record in records] == [True, False, True]
    assert "404" in records[1]["error"]
    assert records[1]["weeks"] == []


def test_failure_on_the_second_page_does_not_keep_half_the_history() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.params["page"] == "2":
            return httpx.Response(500)
        return small_repository(request)

    record = fetch(answer, [1], pages=2)[0]

    assert "500" in record["error"]
    assert record["weeks"] == []


def test_renamed_repository_is_followed_and_keeps_its_id() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/repositories/1/stargazers/history":
            location = "https://api.github.com/moved?page=1"
            return httpx.Response(301, headers={"location": location})
        return httpx.Response(200, json=read_fixture("renamed_history_p1"))

    record = fetch(answer, [1])[0]

    assert record["repo_id"] == 1
    assert record["error"] is None
    assert len(record["weeks"]) == 30


def test_rejected_token_stops_the_run() -> None:
    with pytest.raises(BadTokenError):
        fetch(lambda request: httpx.Response(401), [1, 2, 3])


def test_raw_file_returns_what_was_saved(tmp_path: Path) -> None:
    records = fetch(small_repository, [1, 2])
    storage = LocalStorage(tmp_path)

    path = storage.write("run", records)

    assert storage.read("run") == records
    assert list(tmp_path.iterdir()) == [Path(path)]
