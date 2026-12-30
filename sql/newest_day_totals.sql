-- Total stars for the run's newest complete day and the 28 days before it.
SELECT star_date, SUM(stars_added) AS stars
FROM repo_stars_daily
WHERE run_id = @run_id
GROUP BY star_date
ORDER BY star_date DESC
LIMIT 29;
