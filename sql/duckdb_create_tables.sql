-- Local tables only. In the cloud, Terraform creates the same tables in BigQuery.

CREATE TABLE IF NOT EXISTS tracked_repos (
    repo_id BIGINT NOT NULL,
    full_name VARCHAR NOT NULL,
    language VARCHAR,
    tool_category VARCHAR,
    list_version INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS repo_stars_staging (
    repo_id BIGINT NOT NULL,
    star_date DATE NOT NULL,
    stars_added INTEGER NOT NULL,
    run_id VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS repo_stars_daily (
    repo_id BIGINT NOT NULL,
    star_date DATE NOT NULL,
    stars_added INTEGER NOT NULL,
    run_id VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS trend_daily (
    trend_date DATE NOT NULL,
    kind VARCHAR NOT NULL,
    name VARCHAR NOT NULL,
    tool_category VARCHAR,
    stars_added BIGINT NOT NULL,
    stars_28d BIGINT,
    stars_prev_28d BIGINT,
    momentum DOUBLE
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id VARCHAR NOT NULL,
    started_at TIMESTAMP NOT NULL,
    finished_at TIMESTAMP,
    code_version VARCHAR NOT NULL,
    status VARCHAR NOT NULL,
    repos_expected INTEGER,
    repos_loaded INTEGER,
    rows_rejected INTEGER
);
