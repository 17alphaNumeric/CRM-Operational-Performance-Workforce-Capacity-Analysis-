-- Q: What changed? Each department's last 6 months against the 6 months before.
--    utilisation = tickets handled / planned workload for the same months
WITH bounds AS (
    SELECT strftime('%Y-%m', as_of, 'start of month', '-5 months')  AS cur_start,
           strftime('%Y-%m', as_of, 'start of month', '-11 months') AS prev_start
    FROM snapshot
), capacity AS (
    SELECT department, COUNT(*) AS agents, SUM(assigned_workload) AS monthly_plan
    FROM employees GROUP BY department
), agg AS (
    SELECT department,
           SUM(created_month >= cur_start) AS cur_n, SUM(created_month < cur_start) AS prev_n,
           100.0 * SUM(created_month >= cur_start AND sla_status = 'Met')
                 / SUM(created_month >= cur_start AND sla_status <> 'Pending') AS cur_sla,
           100.0 * SUM(created_month < cur_start AND sla_status = 'Met')
                 / SUM(created_month < cur_start AND sla_status <> 'Pending') AS prev_sla
    FROM v_ticket_facts CROSS JOIN bounds
    WHERE created_month >= prev_start GROUP BY department
)
SELECT a.department, c.agents, c.monthly_plan, a.prev_n AS prior_6m_tickets, a.cur_n AS last_6m_tickets,
       ROUND(100.0 * (a.cur_n - a.prev_n) / a.prev_n, 1) AS volume_change_pct,
       ROUND(100.0 * a.prev_n / (c.monthly_plan * 6), 1) AS prior_utilisation_pct,
       ROUND(100.0 * a.cur_n  / (c.monthly_plan * 6), 1) AS last_utilisation_pct,
       ROUND(a.prev_sla, 1) AS prior_sla_pct, ROUND(a.cur_sla, 1) AS last_sla_pct,
       ROUND(a.cur_sla - a.prev_sla, 1) AS sla_change_pts
FROM agg a JOIN capacity c USING (department)
ORDER BY sla_change_pts;
