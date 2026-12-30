-- Daily stars for one language or tool.
SELECT trend_date, stars_added
FROM trend_daily
WHERE kind = @kind AND name = @name
ORDER BY trend_date;
