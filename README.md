# GitHub tech trends

[![CI](https://github.com/nikhil8v/TechTrends/actions/workflows/ci.yml/badge.svg)](https://github.com/nikhil8v/TechTrends/actions/workflows/ci.yml)

A daily pipeline and dashboard that show which programming languages and developer tools
are gaining GitHub stars fastest.

![The dashboard, showing languages ranked by momentum and a chart of daily stars](docs/dashboard.png)

**Status:** the pipeline and dashboard run locally on real data. The Google Cloud version is
written and validated, but not deployed, so there is no live link.

## The problem

GitHub shows what is popular, but not whether interest is speeding up or fading. This helps
a student or junior developer who is choosing what to learn next.

**Momentum** is the stars gained in the last 28 complete days divided by the stars gained in
the 28 days before. Above 1 means interest is speeding up. It is left empty when the earlier
period has fewer than 50 stars.

## Key features

- Ranks languages and developer tools by momentum, with a chart of daily stars for each one.
- Fetches star history from the GitHub API, with retries and rate-limit handling.
- Can be run again safely: loading uses `MERGE`, so a repeated run creates no duplicates.
- Checks the data before publishing. If a check fails, the previous results stay live.
- Runs offline from a saved sample, with no GitHub token or cloud account.

## Technology stack

| Area | Tools |
|---|---|
| Language | Python 3.14, SQL |
| Data | DuckDB locally, with BigQuery and Cloud Storage code for Google Cloud |
| Dashboard | Streamlit, Altair, pandas |
| API client | httpx |
| Quality | pytest, Ruff, GitHub Actions |
| Packaging and infrastructure | uv, Docker, Terraform (validated, not deployed) |

## Results

Measured on 30 December 2026, on one laptop:

| Measurement | Result |
|---|---|
| Repositories loaded | 1,923 of 1,923 |
| History | 771,683 rows covering 415 days |
| Time for a full backfill | 6 minutes 43 seconds |
| Totals compared with GitHub's own counts | 17 of 20 equal, and 3 different by one star |
| Google Cloud cost and speed | Not measured yet |

## Architecture

```mermaid
flowchart LR
    GitHub[GitHub star history API] --> Fetch --> Load --> Check --> Publish --> Dashboard
    Fetch -.-> Raw[(Raw files)]
    Load -.-> Warehouse[(DuckDB or BigQuery)]
    Publish -.-> Warehouse
```

[More diagrams](docs/architecture.md) show a daily run, the tables and the deployment.

## How a run works

1. **Fetch** star history from GitHub and save the unchanged responses in `data/raw/`.
2. **Load** the complete days with a `MERGE`, so running twice never creates duplicates.
3. **Check** the data. Nothing is published if any of these is true:
   - Fewer than 98% of the expected repositories loaded.
   - A repository and date pair repeats, or a value is negative.
   - The newest complete day is more than 3 days old.
   - The newest day's stars are under half the average of the 28 days before it.
4. **Publish** the trends in one transaction. If a check fails, the previous results stay live.

## Quick start

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and `make`.
On Windows, `winget install ezwinports.make` installs `make`.

```
git clone https://github.com/nikhil8v/TechTrends.git
cd TechTrends
make setup
make demo
```

`make demo` runs the pipeline on a small saved sample and opens the dashboard at
http://localhost:8501. It needs no GitHub token or cloud account. Press Ctrl+C to stop.

## Use real data

1. Create a GitHub token that can read public repositories. It needs no other permissions.
2. Copy `.env.example` to `.env` and fill in `GITHUB_TOKEN`.
3. Run `make backfill` once, then `make dashboard`.
4. Run `make run` each day to update the results.

While the pipeline is running, the dashboard may say that the results can't be read. DuckDB
lets only one program use its file at a time. Reload the page when the run finishes.

## Commands

| Command | What it does |
|---|---|
| `make setup` | Install everything needed for local use |
| `make demo` | Run the pipeline on sample data and open the dashboard |
| `make repos` | Build a new version of the tracked repository list from GitHub |
| `make backfill` | Load about a year of real history |
| `make run` | Run the daily pipeline |
| `make reload RUN_ID=...` | Load a saved raw file again |
| `make dashboard` | Open the dashboard on your own data |
| `make reconcile` | Compare 20 full histories with GitHub's own counts |
| `make lint` | Run the code checks |
| `make format` | Fix formatting and simple lint problems |
| `make test` | Run the tests |

Add `LIMIT=50` to `repos`, `backfill` or `run` for a quick trial.

### Environment variables

| Variable | Needed for | Meaning |
|---|---|---|
| `GITHUB_TOKEN` | `backfill`, `run`, `reconcile` | A token that can read public repositories |
| `BIGQUERY_DATASET` | Google Cloud only | Use this BigQuery dataset instead of DuckDB |
| `RAW_BUCKET` | Google Cloud only | Use this Cloud Storage bucket instead of `data/raw/` |
| `GOOGLE_CLOUD_PROJECT` | Google Cloud only | The project that owns them |
| `CODE_VERSION` | Google Cloud only | The Git commit, saved with each run |

## The tracked repository list

`config/languages.yaml` and `config/tools.yaml` say what to track. `make repos` turns them
into `config/tracked_repos_v1.csv`, or the next unused version number, so an existing list
is never replaced. Add `LIMIT=50` for a trial list, saved in `data/` instead.

This works without a GitHub token but is slow, because GitHub allows fewer searches. To use
a token, copy `.env.example` to `.env` and fill in `GITHUB_TOKEN`.

- A repository that is both a tool and in a language's top 100 has one row with both columns
  filled in. It is fetched once and counted in both.
- A tool outside its language's top 100 has an empty `language`, so its stars count towards
  the tool only.
- The lists include popular link collections, such as `awesome-go`, as well as software.

## Project structure

```
├── .github/workflows/     # tests on each change, and deployment (switched off)
├── config/                # languages, tools and the tracked repository list
├── dashboard/app.py       # the Streamlit page
├── docs/                  # architecture, decisions, runbook and source notes
├── infra/                 # Terraform for staging and production
├── sample_data/           # real data for the demo
├── sql/                   # queries shared by DuckDB and BigQuery
├── src/tech_trends/
│   ├── cli.py             # the commands
│   ├── github_client.py   # requests, retries and rate limits
│   ├── repo_list.py       # builds the tracked repository list
│   ├── pipeline.py        # runs the four steps in order
│   ├── fetch.py  load.py  checks.py  publish.py
│   ├── reconcile.py       # compares our totals with GitHub's
│   ├── storage.py         # local files or Cloud Storage
│   ├── warehouse.py       # DuckDB or BigQuery
│   └── settings.py
└── tests/                 # unit and integration tests, with saved GitHub responses
```

## Testing and deployment

- **64 tests** (`make test`) use saved GitHub responses and a temporary DuckDB file. Each publishing rule has
  a test proving that bad data leaves the previous results in place.
- **CI** runs the tests, builds the container image and validates the Terraform.
- **Deployment** is designed to test an image in staging, wait for approval, then release the
  same image to production. GitHub signs in without stored keys. It has never been run.
- **Alerts** are defined for failed runs, for 26 hours without a success, and for spending.

## Main decisions

- **GitHub's star history, not GH Archive,** which lost many of its 2026 events.
- **Reload 30 weeks every day,** because removed stars change past days.
- **Check before publishing,** so readers see slightly old results rather than wrong ones.
- **One scheduled job, not Airflow,** because four steps in a fixed order don't need more.

[All decisions and their trade-offs](docs/decisions.md)

## Known limits

- Stars show interest, not use.
- The list is made of today's top repositories, so it favours past winners.
- One very popular repository can change the result for a whole language.
- The Google Cloud code has been tested only with fake clients.

## Future improvements

- Deploy to staging and add a live link.
- Test the BigQuery version with real data.
- Limit how much one repository can affect a language.

## More documents

- [Project brief](docs/brief.md)
- [How the GitHub data behaves](docs/source-notes.md)
- [Runbook](docs/runbook.md)
- [Google Cloud setup and cost](infra/README.md)

## Licence

[MIT](LICENSE)
