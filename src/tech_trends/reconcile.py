"""Compares full star histories with GitHub's own counts."""

from datetime import UTC, datetime

from tech_trends.fetch import fetch_star_history
from tech_trends.github_client import GitHubClient
from tech_trends.repo_list import TrackedRepo

SAMPLE_SIZE = 20
MAX_PAGES = 100  # the most GitHub allows

# People can add or remove stars between our requests, so allow a tiny difference.
ALLOWED_DIFFERENCE = 0.001


def reconcile(client: GitHubClient, repos: list[TrackedRepo]) -> bool:
    """Print the comparison and return True if every repository matches."""
    sample = repos[:: max(len(repos) // SAMPLE_SIZE, 1)][:SAMPLE_SIZE]
    all_match = True
    print(f"{'Repository':<45}{'History':>10}{'Count':>10}{'Difference':>12}")
    for record in fetch_star_history(client, sample, MAX_PAGES, datetime.now(UTC)):
        if record["error"]:
            print(f"{record['full_name']:<45}{record['error']}")
            all_match = False
            continue
        history = sum(sum(week["days"]) for week in record["weeks"])
        count = client.get_json(f"/repositories/{record['repo_id']}/stargazers/count")["count"]
        print(f"{record['full_name']:<45}{history:>10}{count:>10}{history - count:>12}")
        if abs(history - count) > max(ALLOWED_DIFFERENCE * count, 2):
            all_match = False
    return all_match
