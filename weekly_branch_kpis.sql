-- Weekly KPIs per branch, with a 4-week rolling SLA rate and week-over-week change.
-- Shows: CTEs, aggregation, window functions (AVG OVER with a frame, LAG).
WITH weekly AS (
    SELECT
        branch,
        region,
        is_pilot_branch,
        week,
        is_post_launch,
        COUNT(*)                                              AS cases,
        ROUND(AVG(tat_hours), 2)                              AS avg_tat_hours,
        SUM(CASE WHEN tat_hours <= :sla_hours THEN 1 ELSE 0 END) AS cases_within_sla
    FROM cases
    GROUP BY branch, region, is_pilot_branch, week, is_post_launch
)
SELECT
    branch,
    region,
    is_pilot_branch,
    week,
    is_post_launch,
    cases,
    avg_tat_hours,
    cases_within_sla,
    ROUND(1.0 * cases_within_sla / cases, 4) AS sla_rate,
    ROUND(AVG(1.0 * cases_within_sla / cases) OVER (
        PARTITION BY branch ORDER BY week
        ROWS BETWEEN 3 PRECEDING AND CURRENT ROW), 4)      AS sla_rate_4wk_avg,
    ROUND(avg_tat_hours - LAG(avg_tat_hours) OVER (
        PARTITION BY branch ORDER BY week), 2)              AS tat_change_vs_last_week
FROM weekly
ORDER BY branch, week;
