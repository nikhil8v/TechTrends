"""Sends requests to GitHub, and waits and retries when GitHub asks us to."""

import logging
import time
from collections.abc import Callable, Mapping
from typing import Any

import httpx

logger = logging.getLogger(__name__)

API_URL = "https://api.github.com"
API_VERSION = "2026-03-10"
MAX_ATTEMPTS = 4

# Stop just before the hourly allowance runs out. Several requests can be in progress at
# once, so we keep a few spare.
SPARE_REQUESTS = 50


class GitHubError(Exception):
    """GitHub did not give us a usable answer."""


class BadTokenError(GitHubError):
    """GitHub rejected our token, so every other request would fail too."""


class GitHubClient:
    def __init__(
        self,
        token: str | None = None,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], float] = time.time,
    ) -> None:
        """Tests pass their own transport and clock, so they need no internet and never wait."""
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": API_VERSION,
            "User-Agent": "tech-trends",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self.has_token = token is not None
        self.sleep = sleep
        self.now = now
        # Every thread using this client waits until this time before its next request.
        self._paused_until = 0.0
        self._http = httpx.Client(
            base_url=API_URL,
            headers=headers,
            timeout=30,
            follow_redirects=True,  # GitHub redirects renamed repositories
            transport=transport,
        )

    def get_json(self, path: str, params: Mapping[str, str | int] | None = None) -> Any:  # noqa: ANN401 - JSON can hold any type
        """Return the JSON at a path. Retry problems that are likely to be temporary."""
        for attempt in range(1, MAX_ATTEMPTS + 1):
            self._wait_if_paused()
            try:
                response = self._http.get(path, params=params)
                self._pause_if_nearly_used_up(response)
                if response.is_success:
                    return response.json()
            except (httpx.RequestError, ValueError) as error:  # ValueError: not valid JSON
                problem = f"no usable response ({type(error).__name__})"
                retry_wait = 2.0**attempt
            else:
                problem = f"GitHub returned {response.status_code}"
                if response.status_code == 401:
                    raise BadTokenError("GitHub rejected the token. Check GITHUB_TOKEN.")
                if is_rate_limited(response):
                    self._pause(rate_limit_wait(response, attempt, self.now()))
                    retry_wait = 0.0
                elif response.status_code >= 500:
                    retry_wait = 2.0**attempt
                else:
                    raise GitHubError(f"{path}: {problem}")

            logger.warning("%s: %s (attempt %d of %d)", path, problem, attempt, MAX_ATTEMPTS)
            if retry_wait and attempt < MAX_ATTEMPTS:
                self.sleep(retry_wait)
        raise GitHubError(f"{path}: {problem} after {MAX_ATTEMPTS} attempts")

    def _wait_if_paused(self) -> None:
        seconds = self._paused_until - self.now()
        if seconds > 0:
            self.sleep(seconds)

    def _pause(self, seconds: float) -> None:
        logger.warning("Pausing requests to GitHub for %.0f seconds", seconds)
        self._paused_until = max(self._paused_until, self.now() + seconds)

    def _pause_if_nearly_used_up(self, response: httpx.Response) -> None:
        """Pause until the hourly allowance resets. Search has its own, much smaller one."""
        headers = response.headers
        if headers.get("x-ratelimit-resource") != "core" or not response.is_success:
            return
        if int(headers["x-ratelimit-remaining"]) <= min(
            SPARE_REQUESTS, int(headers["x-ratelimit-limit"]) // 10
        ):
            self._pause(seconds_until_reset(response, self.now()))


def is_rate_limited(response: httpx.Response) -> bool:
    """A 403 can also mean "not allowed", so look for signs of a rate limit."""
    if response.status_code == 429:
        return True
    return response.status_code == 403 and (
        "retry-after" in response.headers
        or response.headers.get("x-ratelimit-remaining") == "0"
        or "rate limit" in response.text.lower()
    )


def rate_limit_wait(response: httpx.Response, attempt: int, now: float) -> float:
    """Return the seconds to wait, following GitHub's rate-limit guidance."""
    if "retry-after" in response.headers:
        return float(response.headers["retry-after"])
    if response.headers.get("x-ratelimit-remaining") == "0":
        return seconds_until_reset(response, now)
    # GitHub asks for at least a minute, then longer after each failure.
    return 60.0 * 2 ** (attempt - 1)


def seconds_until_reset(response: httpx.Response, now: float) -> float:
    return max(float(response.headers["x-ratelimit-reset"]) - now, 0) + 1
