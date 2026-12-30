UPDATE pipeline_runs
SET
    finished_at = @finished_at,
    status = @status,
    repos_expected = @repos_expected,
    repos_loaded = @repos_loaded,
    rows_rejected = @rows_rejected
WHERE run_id = @run_id;
