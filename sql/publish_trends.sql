-- Recalculate every trend. The transaction means readers see the old results or the new
-- ones, never a mixture.
BEGIN TRANSACTION;

DELETE FROM trend_daily WHERE TRUE;

INSERT INTO trend_daily (
    trend_date, kind, name, tool_category, stars_added, stars_28d, stars_prev_28d, momentum
)
WITH repos_with_data AS (
    SELECT repo_id, full_name, language, tool_category
    FROM tracked_repos
    WHERE list_version = @list_version
        AND repo_id IN (SELECT repo_id FROM repo_stars_daily)
),

-- A repository that is both a tool and in a language's top 100 appears here twice.
members AS (
    SELECT repo_id, 'language' AS kind, language AS name, '' AS tool_category
    FROM repos_with_data
    WHERE COALESCE(language, '') <> ''
    UNION ALL
    SELECT repo_id, 'tool' AS kind, full_name AS name, tool_category
    FROM repos_with_data
    WHERE COALESCE(tool_category, '') <> ''
),

names AS (
    SELECT DISTINCT kind, name, tool_category FROM members
),

days AS (
    SELECT DISTINCT star_date FROM repo_stars_daily
),

stars AS (
    SELECT members.kind, members.name, daily.star_date, SUM(daily.stars_added) AS stars_added
    FROM members
    INNER JOIN repo_stars_daily AS daily ON daily.repo_id = members.repo_id
    GROUP BY members.kind, members.name, daily.star_date
),

-- Every name has a row for every day, so counting 28 rows back is counting 28 days back.
every_day AS (
    SELECT
        days.star_date AS trend_date,
        names.kind,
        names.name,
        names.tool_category,
        COALESCE(stars.stars_added, 0) AS stars_added
    FROM names
    CROSS JOIN days
    LEFT JOIN stars
        ON stars.kind = names.kind
        AND stars.name = names.name
        AND stars.star_date = days.star_date
),

totals AS (
    SELECT
        trend_date,
        kind,
        name,
        tool_category,
        stars_added,
        ROW_NUMBER() OVER (PARTITION BY kind, name ORDER BY trend_date) AS day_number,
        SUM(stars_added) OVER (
            PARTITION BY kind, name ORDER BY trend_date
            ROWS BETWEEN 27 PRECEDING AND CURRENT ROW
        ) AS last_28,
        SUM(stars_added) OVER (
            PARTITION BY kind, name ORDER BY trend_date
            ROWS BETWEEN 55 PRECEDING AND 28 PRECEDING
        ) AS previous_28
    FROM every_day
)

SELECT
    trend_date,
    kind,
    name,
    tool_category,
    stars_added,
    -- Leave totals empty until there are enough days to fill them.
    CASE WHEN day_number >= 28 THEN last_28 END AS stars_28d,
    CASE WHEN day_number >= 56 THEN previous_28 END AS stars_prev_28d,
    CASE WHEN day_number >= 56 AND previous_28 >= 50 THEN last_28 / previous_28 END AS momentum
FROM totals;

COMMIT TRANSACTION;
