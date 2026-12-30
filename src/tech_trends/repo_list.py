"""Builds the list of repositories we track, using GitHub's search."""

import csv
import logging
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any

import yaml

from tech_trends.github_client import GitHubClient, GitHubError

logger = logging.getLogger(__name__)

REPOS_PER_LANGUAGE = 100
TOOLS_PER_SEARCH = 20
SEARCH_ATTEMPTS = 3

# A broad search can time out and miss the most popular repositories, so we start with a
# high minimum and lower it only for languages with too few results.
MINIMUM_STARS = (5000, 1000, 100)

# GitHub allows 30 searches a minute with a token. Without one, it blocked searches that
# were 6.5 seconds apart and accepted them 15 seconds apart.
SECONDS_BETWEEN_SEARCHES_WITH_TOKEN = 3
SECONDS_BETWEEN_SEARCHES_WITHOUT_TOKEN = 15


@dataclass
class TrackedRepo:
    """One repository. It can have a language, a tool category or both."""

    repo_id: int
    full_name: str
    language: str
    tool_category: str
    list_version: int


def read_languages(path: Path) -> list[str]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))["languages"]


def read_tools(path: Path) -> dict[str, str]:
    """Return each tool's repository name and its category."""
    categories = yaml.safe_load(path.read_text(encoding="utf-8"))["tools"]
    category_by_tool: dict[str, str] = {}
    for category, names in categories.items():
        for name in names:
            if name in category_by_tool:
                raise ValueError(f"{name} is listed twice in {path}")
            category_by_tool[name] = category
    return category_by_tool


def search_repositories(client: GitHubClient, query: str) -> list[dict[str, Any]]:
    """Return up to 100 matching repositories, most stars first."""
    pause = (
        SECONDS_BETWEEN_SEARCHES_WITH_TOKEN
        if client.has_token
        else SECONDS_BETWEEN_SEARCHES_WITHOUT_TOKEN
    )
    for _ in range(SEARCH_ATTEMPTS):
        client.sleep(pause)
        result = client.get_json(
            "/search/repositories",
            params={"q": query, "sort": "stars", "order": "desc", "per_page": 100},
        )
        if not result["incomplete_results"]:
            return result["items"]
        logger.warning("GitHub's search ran out of time. Trying again: %s", query)
    raise GitHubError(f"Search was incomplete {SEARCH_ATTEMPTS} times: {query}")


def find_top_repositories(client: GitHubClient, language: str, count: int) -> list[dict[str, Any]]:
    """Return a language's repositories with the most stars, without archived ones or forks."""
    for minimum in MINIMUM_STARS:
        # Search leaves out forks unless asked to include them.
        query = f'language:"{language}" archived:false stars:>={minimum}'
        repositories = search_repositories(client, query)
        if len(repositories) >= count:
            return repositories[:count]
    raise GitHubError(f"Found only {len(repositories)} of {count} repositories for {language}")


def find_tools(client: GitHubClient, names: list[str]) -> dict[str, dict[str, Any]]:
    """Return the repository for each tool name. Fail if any tool cannot be used."""
    found: dict[str, dict[str, Any]] = {}
    for start in range(0, len(names), TOOLS_PER_SEARCH):
        group = names[start : start + TOOLS_PER_SEARCH]
        query = " ".join(f"repo:{name}" for name in group) + " archived:false"
        for repository in search_repositories(client, query):
            found[repository["full_name"].lower()] = repository

    missing = [name for name in names if name.lower() not in found]
    if missing:
        raise GitHubError(
            "These tools were renamed, archived, removed or are forks. "
            f"Update config/tools.yaml: {', '.join(missing)}"
        )
    return {name: found[name.lower()] for name in names}


def build_repo_list(
    client: GitHubClient,
    languages: list[str],
    category_by_tool: dict[str, str],
    list_version: int,
    limit: int | None = None,
) -> list[TrackedRepo]:
    """Return one row per repository, even when it is both a tool and in a language's top."""
    repos_per_language = REPOS_PER_LANGUAGE
    tool_names = list(category_by_tool)
    if limit is not None:
        # Share a small trial evenly between the languages, then fill the rest with tools.
        repos_per_language = min(limit // (len(languages) + 1), REPOS_PER_LANGUAGE)
        if repos_per_language == 0:
            raise ValueError(f"The limit must be at least {len(languages) + 1}")
        tool_names = tool_names[: limit - repos_per_language * len(languages)]

    repos_by_id: dict[int, TrackedRepo] = {}
    for language in languages:
        logger.info("Finding the top %d %s repositories", repos_per_language, language)
        for item in find_top_repositories(client, language, repos_per_language):
            repo = TrackedRepo(item["id"], item["full_name"], language, "", list_version)
            repos_by_id.setdefault(repo.repo_id, repo)

    logger.info("Finding %d tools", len(tool_names))
    for name, item in find_tools(client, tool_names).items():
        # A tool outside its language's top 100 has no language here, so its stars count
        # towards the tool only.
        repo = TrackedRepo(item["id"], item["full_name"], "", "", list_version)
        repos_by_id.setdefault(repo.repo_id, repo).tool_category = category_by_tool[name]

    return sorted(repos_by_id.values(), key=lambda repo: repo.repo_id)


def next_list_version(config_folder: Path) -> int:
    """Return the first unused version number, so an existing list is never replaced."""
    version = 1
    while list_path(config_folder, version).exists():
        version += 1
    return version


def list_path(config_folder: Path, list_version: int) -> Path:
    return config_folder / f"tracked_repos_v{list_version}.csv"


def write_repo_list(path: Path, repos: list[TrackedRepo]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        columns = [field.name for field in fields(TrackedRepo)]
        writer = csv.DictWriter(file, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(asdict(repo) for repo in repos)


def read_repo_list(path: Path) -> list[TrackedRepo]:
    with path.open(encoding="utf-8", newline="") as file:
        return [
            TrackedRepo(
                repo_id=int(row["repo_id"]),
                full_name=row["full_name"],
                language=row["language"],
                tool_category=row["tool_category"],
                list_version=int(row["list_version"]),
            )
            for row in csv.DictReader(file)
        ]
