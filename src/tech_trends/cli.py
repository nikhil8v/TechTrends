"""The pipeline's command line. Each phase adds its commands here."""

import argparse
import logging
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from tech_trends import repo_list
from tech_trends.checks import ChecksFailedError
from tech_trends.fetch import PAGES_BY_MODE, fetch_star_history
from tech_trends.github_client import GitHubClient, GitHubError
from tech_trends.pipeline import process_run
from tech_trends.reconcile import reconcile
from tech_trends.settings import (
    CONFIG_FOLDER,
    DATA_FOLDER,
    DEMO_WAREHOUSE_FILE,
    LIST_VERSION,
    SAMPLE_FOLDER,
    read_code_version,
    read_github_token,
)
from tech_trends.storage import LocalStorage, open_storage
from tech_trends.warehouse import DuckDBWarehouse, WarehouseError, open_warehouse


def main(arguments: Sequence[str] | None = None) -> None:
    """Read the command line and run the chosen command."""
    parser = argparse.ArgumentParser(prog="tech-trends", description="GitHub tech trends pipeline")
    parser.add_argument("--version", action="version", version=read_code_version())
    commands = parser.add_subparsers(dest="command")
    repos = commands.add_parser("repos", help="build a new version of the tracked repository list")
    repos.add_argument("--limit", type=int, help="build a small trial list of this many rows")
    run = commands.add_parser("run", help="fetch, load, check and publish star history")
    run.add_argument("mode", choices=PAGES_BY_MODE, help="daily: 30 weeks, backfill: 60 weeks")
    run.add_argument("--limit", type=int, help="use only this many repositories")
    reload = commands.add_parser("reload", help="load a saved raw file again and publish it")
    reload.add_argument("run_id", help="the raw file's name without .jsonl.gz")
    commands.add_parser("demo", help="run the pipeline on saved sample data")
    commands.add_parser("reconcile", help="compare 20 full histories with GitHub's own counts")
    options = parser.parse_args(arguments)

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # it logs every request otherwise

    try:
        if options.command == "repos":
            build_repos(options.limit)
        elif options.command == "run":
            run_pipeline(options.mode, options.limit)
        elif options.command == "reload":
            reload_run(options.run_id)
        elif options.command == "demo":
            run_demo()
        elif options.command == "reconcile":
            run_reconcile()
        else:
            parser.print_help()
    except (ChecksFailedError, GitHubError, ValueError, WarehouseError) as error:
        sys.exit(f"Error: {error}")


def build_repos(limit: int | None) -> None:
    """Build the tracked repository list and save it as CSV."""
    languages = repo_list.read_languages(CONFIG_FOLDER / "languages.yaml")
    category_by_tool = repo_list.read_tools(CONFIG_FOLDER / "tools.yaml")
    list_version = repo_list.next_list_version(CONFIG_FOLDER)
    # A trial goes to the data folder, so it can't be mistaken for a real version.
    path = (
        repo_list.list_path(CONFIG_FOLDER, list_version)
        if limit is None
        else DATA_FOLDER / "tracked_repos_trial.csv"
    )

    client = GitHubClient(read_github_token())
    repos = repo_list.build_repo_list(client, languages, category_by_tool, list_version, limit)
    repo_list.write_repo_list(path, repos)

    in_both = sum(bool(repo.language and repo.tool_category) for repo in repos)
    print(f"Saved {len(repos)} repositories to {path}. {in_both} count as both language and tool.")


def read_tracked_repos() -> list[repo_list.TrackedRepo]:
    return repo_list.read_repo_list(repo_list.list_path(CONFIG_FOLDER, LIST_VERSION))


def make_run_id(started_at: datetime) -> str:
    return started_at.strftime("%Y%m%dT%H%M%SZ")


def make_star_client() -> GitHubClient:
    token = read_github_token()
    if token is None:
        raise ValueError("Star history needs a GitHub token. Set GITHUB_TOKEN in .env.")
    return GitHubClient(token)


def run_pipeline(mode: str, limit: int | None) -> None:
    """Fetch, load, check and publish star history."""
    client = make_star_client()
    started_at = datetime.now(UTC)
    run_id = make_run_id(started_at)
    repos = read_tracked_repos()
    storage = open_storage()

    def fetch_and_save() -> list[dict[str, Any]]:
        pages = PAGES_BY_MODE[mode]
        records = list(fetch_star_history(client, repos[:limit], pages, started_at))
        storage.write(run_id, records)
        return records

    with open_warehouse() as warehouse:
        result = process_run(warehouse, run_id, started_at, repos, fetch_and_save)
    print(f"Published run {run_id} with {result.repos_loaded} of {result.repos_expected} repos")


def reload_run(old_run_id: str) -> None:
    """Load, check and publish a saved raw file. The age check refuses files that are too old."""
    started_at = datetime.now(UTC)
    run_id = make_run_id(started_at)
    storage = open_storage()
    with open_warehouse() as warehouse:
        process_run(
            warehouse, run_id, started_at, read_tracked_repos(), lambda: storage.read(old_run_id)
        )
    print(f"Published run {run_id} from the raw file of {old_run_id}")


def run_demo() -> None:
    """Load, check and publish the saved sample, as if it were the day it was downloaded."""
    records = list(LocalStorage(SAMPLE_FOLDER).read("demo"))
    started_at = datetime.fromisoformat(records[0]["run_started_at"])
    sample_ids = {record["repo_id"] for record in records}
    repos = [repo for repo in read_tracked_repos() if repo.repo_id in sample_ids]

    DEMO_WAREHOUSE_FILE.unlink(missing_ok=True)
    with DuckDBWarehouse(DEMO_WAREHOUSE_FILE) as warehouse:
        process_run(warehouse, "demo", started_at, repos, lambda: records)
    print(f"Published the demo with {len(records)} repositories")


def run_reconcile() -> None:
    if not reconcile(make_star_client(), read_tracked_repos()):
        sys.exit("Error: at least one repository did not match")


if __name__ == "__main__":
    main()
