-- The newest trend for every language and tool.
SELECT trend_date, kind, name, tool_category, stars_28d, stars_prev_28d, momentum
FROM trend_daily
WHERE trend_date = (SELECT MAX(trend_date) FROM trend_daily)
ORDER BY kind, momentum DESC NULLS LAST, stars_28d DESC, name;
