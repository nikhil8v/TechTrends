import httpx
import pytest

from tech_trends.github_client import MAX_ATTEMPTS, BadTokenError, GitHubClient, GitHubError

START = 1_000_000.0


class FakeClock:
    """A clock that jumps forward instead of waiting, and remembers each wait."""

    def __init__(self) -> None:
        self.time = START
        self.waits: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)
        self.time += seconds


def make_client(responses: list[httpx.Response | Exception]) -> tuple[GitHubClient, list[float]]:
    """Return a client that gets these responses in order, and a list of its waits."""
    remaining = iter(responses)

    def handler(request: httpx.Request) -> httpx.Response:
        response = next(remaining)
        if isinstance(response, Exception):
            raise response
        return response

    clock = FakeClock()
    transport = httpx.MockTransport(handler)
    client = GitHubClient(transport=transport, sleep=clock.sleep, now=lambda: clock.time)
    return client, clock.waits


def allowance(remaining: int, resource: str = "core") -> dict[str, str]:
    """Return GitHub's rate-limit headers, with a reset 100 seconds after the start."""
    return {
        "x-ratelimit-resource": resource,
        "x-ratelimit-limit": "5000",
        "x-ratelimit-remaining": str(remaining),
        "x-ratelimit-reset": str(int(START) + 100),
    }


OK = httpx.Response(200, json={"ok": True})


def test_success_does_not_wait() -> None:
    client, waits = make_client([httpx.Response(200, json={"ok": True}, headers=allowance(4000))])

    assert client.get_json("/x") == {"ok": True}
    assert waits == []


def test_retry_after_is_respected() -> None:
    client, waits = make_client([httpx.Response(429, headers={"retry-after": "7"}), OK])

    assert client.get_json("/x") == {"ok": True}
    assert waits == [7]


def test_used_up_limit_waits_until_reset() -> None:
    client, waits = make_client([httpx.Response(403, headers=allowance(0)), OK])

    assert client.get_json("/x") == {"ok": True}
    assert waits == [101]


def test_pauses_before_the_hourly_allowance_runs_out() -> None:
    client, waits = make_client([httpx.Response(200, json={}, headers=allowance(50)), OK])

    client.get_json("/x")
    assert waits == []
    client.get_json("/x")
    assert waits == [101]


def test_small_search_allowance_does_not_pause_other_requests() -> None:
    client, waits = make_client(
        [httpx.Response(200, json={}, headers=allowance(5, resource="search")), OK]
    )

    client.get_json("/x")
    client.get_json("/x")

    assert waits == []


def test_secondary_limit_waits_longer_each_time() -> None:
    message = {"message": "You have exceeded a secondary rate limit."}
    client, waits = make_client([httpx.Response(403, json=message) for _ in range(2)] + [OK])

    client.get_json("/x")

    assert waits == [60, 120]


def test_temporary_errors_are_retried() -> None:
    not_json = httpx.Response(200, text="<html>")
    client, waits = make_client([httpx.Response(502), httpx.ConnectError("down"), not_json, OK])

    assert client.get_json("/x") == {"ok": True}
    assert waits == [2, 4, 8]


def test_gives_up_after_the_last_attempt() -> None:
    client, waits = make_client([httpx.Response(500) for _ in range(MAX_ATTEMPTS)])

    with pytest.raises(GitHubError, match="after 4 attempts"):
        client.get_json("/x")
    assert waits == [2, 4, 8]


@pytest.mark.parametrize("status", [403, 404, 422])
def test_permanent_errors_are_not_retried(status: int) -> None:
    client, waits = make_client([httpx.Response(status)])

    with pytest.raises(GitHubError, match=str(status)):
        client.get_json("/x")
    assert waits == []


def test_rejected_token_has_its_own_error() -> None:
    client, _ = make_client([httpx.Response(401)])

    with pytest.raises(BadTokenError, match="GITHUB_TOKEN"):
        client.get_json("/x")


def test_token_is_sent_only_when_there_is_one() -> None:
    seen: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers.get("authorization"))
        return httpx.Response(200, json={})

    for token in (None, "example"):
        GitHubClient(token, transport=httpx.MockTransport(handler)).get_json("/x")

    assert seen == [None, "Bearer example"]
