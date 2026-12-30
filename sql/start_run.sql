INSERT INTO pipeline_runs (run_id, started_at, code_version, status)
VALUES (@run_id, @started_at, @code_version, 'running');
