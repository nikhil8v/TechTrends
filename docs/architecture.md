# Architecture

The pipeline and dashboard run locally. The Google Cloud design below is written as
Terraform and checked with `terraform validate`, but it has not been deployed.

## The whole system

```mermaid
flowchart LR
    GitHub[GitHub star history API]
    subgraph Job[Pipeline job]
        Fetch --> Load --> Check --> Publish
    end
    Raw[(Raw files)]
    Warehouse[(Warehouse)]
    Dashboard[Streamlit dashboard]
    Reader([Reader])

    GitHub --> Fetch
    Fetch --> Raw
    Load --> Warehouse
    Publish --> Warehouse
    Warehouse --> Dashboard --> Reader
```

| Part | Local | Google Cloud |
|---|---|---|
| Raw files | `data/raw/` | Cloud Storage, deleted after 90 days |
| Warehouse | DuckDB file | BigQuery, partitioned by month |
| Pipeline | `make run` | Cloud Run job, started daily by Cloud Scheduler |
| Dashboard | `make dashboard` | Cloud Run service |

The pipeline code is the same in both. `storage.py` and `warehouse.py` choose the local or
cloud version from environment variables, and the queries in `sql/` are shared.

## One daily run

```mermaid
sequenceDiagram
    participant S as Scheduler or person
    participant P as Pipeline
    participant G as GitHub
    participant R as Raw files
    participant W as Warehouse

    S->>P: Start
    P->>W: Record the run as running
    loop Each repository, four at a time
        P->>G: Get 30 weeks of stars
        G-->>P: Weekly counts, or an error to record
    end
    P->>R: Save the unchanged responses
    P->>W: Merge the complete days
    P->>W: Read totals for the checks
    alt Every check passes
        P->>W: Replace the trends in one transaction
        P->>W: Record the run as succeeded
    else A check fails
        P->>W: Record the run as failed
        P-->>S: Exit with an error
        Note over W: The previous trends stay live
    end
```

## The tables

```mermaid
erDiagram
    tracked_repos ||--o{ repo_stars_daily : "repo_id"
    pipeline_runs ||--o{ repo_stars_daily : "run_id"
    tracked_repos }o--o{ trend_daily : "added up into"

    tracked_repos {
        int repo_id
        string full_name
        string language
        string tool_category
        int list_version
    }
    repo_stars_daily {
        int repo_id
        date star_date
        int stars_added
        string run_id
    }
    trend_daily {
        date trend_date
        string kind
        string name
        string tool_category
        int stars_added
        int stars_28d
        int stars_prev_28d
        float momentum
    }
    pipeline_runs {
        string run_id
        timestamp started_at
        timestamp finished_at
        string code_version
        string status
        int repos_expected
        int repos_loaded
        int rows_rejected
    }
```

`repo_stars_staging` has the same columns as `repo_stars_daily`. It holds one run's rows
just before they are merged.

## From pull request to production

This workflow is written but switched off, because the project is not deployed.

```mermaid
flowchart LR
    PR[Pull request] --> CI[Lint, test, build image, validate Terraform]
    CI --> Merge[Merge to main]
    Merge --> Build[Build one image]
    Build --> Staging[Deploy to staging]
    Staging --> Trial[Run on 50 repositories]
    Trial --> Approve{Owner approves?}
    Approve -->|Yes| Production[Deploy the same image to production]
    Approve -->|No| Stop[Production is unchanged]
```
