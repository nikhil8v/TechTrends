SELECT MAX(finished_at) AS finished_at
FROM pipeline_runs
WHERE status = 'succeeded';
