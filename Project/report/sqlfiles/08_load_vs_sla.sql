-- Q: Does overload go with missed SLAs? Every agent-month, grouped by how full it was.
WITH agent_month AS (
    SELECT agent_id, created_month, 1.0 * COUNT(*) / MAX(assigned_workload) AS util,
           SUM(sla_status = 'Met') AS met, SUM(sla_status <> 'Pending') AS decided
    FROM v_ticket_facts GROUP BY agent_id, created_month
)
SELECT CASE WHEN util < 0.70 THEN '1. Under 70%' WHEN util < 0.90 THEN '2. 70-90%'
            WHEN util < 1.10 THEN '3. 90-110%' WHEN util < 1.30 THEN '4. 110-130%'
            ELSE '5. 130% or more' END AS load_band,
       COUNT(*) AS agent_months, SUM(decided) AS tickets,
       ROUND(100.0 * SUM(met) / SUM(decided), 1) AS sla_pct
FROM agent_month GROUP BY load_band ORDER BY load_band;
