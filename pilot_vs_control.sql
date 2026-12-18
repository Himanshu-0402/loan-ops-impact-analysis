-- The 2x2 table behind difference-in-differences: pilot vs control, before vs after.
SELECT
    CASE WHEN is_pilot_branch = 1 THEN 'Pilot' ELSE 'Control' END   AS grp,
    CASE WHEN is_post_launch = 1 THEN 'After' ELSE 'Before' END     AS period,
    COUNT(*)                                                         AS cases,
    ROUND(AVG(tat_hours), 2)                                         AS avg_tat_hours,
    ROUND(AVG(CASE WHEN tat_hours <= :sla_hours THEN 1.0 ELSE 0.0 END), 4) AS sla_rate
FROM cases
GROUP BY grp, period
ORDER BY grp DESC, period DESC;
