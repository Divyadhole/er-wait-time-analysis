
-- 7. Hourly throughput heatmap data
SELECT
    strftime('%H', arrival_time) AS hour,
    COUNT(*)                      AS visits,
    ROUND(AVG(door_to_doc), 1)   AS avg_wait,
    SUM(CASE WHEN lwbs=1 THEN 1 ELSE 0 END) AS lwbs_count
FROM er_visits
GROUP BY hour ORDER BY CAST(hour AS INT);

-- 8. Shift performance comparison
SELECT
    CASE
        WHEN CAST(strftime('%H', arrival_time) AS INT) BETWEEN 6  AND 13 THEN 'Day (6am-2pm)'
        WHEN CAST(strftime('%H', arrival_time) AS INT) BETWEEN 14 AND 21 THEN 'Evening (2pm-10pm)'
        ELSE 'Night (10pm-6am)'
    END AS shift,
    COUNT(*) visits,
    ROUND(AVG(door_to_doc),1) avg_door_to_doc,
    ROUND(100.0*SUM(lwbs)/COUNT(*),2) lwbs_rate_pct
FROM er_visits
GROUP BY shift ORDER BY avg_door_to_doc;
