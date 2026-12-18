-- Rank branches on SLA rate before and after launch, and show how far each one moved.
-- Shows: conditional aggregation, RANK() window function, joining two CTEs.
WITH by_period AS (
    SELECT
        branch,
        is_pilot_branch,
        is_post_launch,
        COUNT(*) AS cases,
        AVG(CASE WHEN tat_hours <= :sla_hours THEN 1.0 ELSE 0.0 END) AS sla_rate
    FROM cases
    GROUP BY branch, is_pilot_branch, is_post_launch
),
pre AS  (SELECT * FROM by_period WHERE is_post_launch = 0),
post AS (SELECT * FROM by_period WHERE is_post_launch = 1)
SELECT
    pre.branch,
    pre.is_pilot_branch,
    ROUND(pre.sla_rate, 4)                         AS sla_rate_pre,
    ROUND(post.sla_rate, 4)                        AS sla_rate_post,
    ROUND(post.sla_rate - pre.sla_rate, 4)         AS sla_rate_change,
    RANK() OVER (ORDER BY pre.sla_rate DESC)       AS rank_pre,
    RANK() OVER (ORDER BY post.sla_rate DESC)      AS rank_post
FROM pre
JOIN post ON post.branch = pre.branch
ORDER BY sla_rate_change DESC;
