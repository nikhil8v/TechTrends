-- Add new days and correct days we already have. Running this twice changes nothing.
MERGE INTO repo_stars_daily AS saved
USING repo_stars_staging AS incoming
ON saved.repo_id = incoming.repo_id AND saved.star_date = incoming.star_date
WHEN MATCHED THEN
    UPDATE SET stars_added = incoming.stars_added, run_id = incoming.run_id
WHEN NOT MATCHED THEN
    INSERT (repo_id, star_date, stars_added, run_id)
    VALUES (incoming.repo_id, incoming.star_date, incoming.stars_added, incoming.run_id);
