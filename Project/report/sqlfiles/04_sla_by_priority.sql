-- Q: Which priorities miss their goal, by how much, and is the average misleading?
--    A few very old tickets pull the mean far above the typical (median) ticket.
WITH ranked AS (
    SELECT priority, resolution_hours,
           ROW_NUMBER() OVER (PARTITION BY priority ORDER BY resolution_hours) AS rn,
           COUNT(*)     OVER (PARTITION BY priority) AS n
    FROM v_ticket_facts WHERE resolved_at IS NOT NULL
), med AS (
    SELECT priority, AVG(resolution_hours) AS median_hours
    FROM ranked WHERE rn IN ((n + 1) / 2, (n + 2) / 2) GROUP BY priority
)
SELECT f.priority, f.target_resolution_hours, COUNT(*) AS tickets,
       SUM(f.sla_status = 'Breached') AS breached,
       ROUND(100.0 * SUM(f.sla_status = 'Met') / SUM(f.sla_status <> 'Pending'), 1) AS sla_pct,
       ROUND(100.0 * f.compliance_goal, 1) AS goal_pct,
       ROUND(100.0 * SUM(f.sla_status = 'Met') / SUM(f.sla_status <> 'Pending') - 100.0 * f.compliance_goal, 1) AS gap_pts,
       ROUND(AVG(f.resolution_hours), 1) AS mean_hours, ROUND(m.median_hours, 1) AS median_hours
FROM v_ticket_facts f JOIN med m USING (priority)
GROUP BY f.priority, f.target_resolution_hours, f.compliance_goal, f.priority_rank, m.median_hours
ORDER BY f.priority_rank;
