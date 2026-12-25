-- Q: Who is over plan, and who has room? (last 3 months, ranked inside each department)
WITH recent AS (
    SELECT f.agent_id, COUNT(*) AS tickets, SUM(sla_status = 'Met') AS met, SUM(sla_status <> 'Pending') AS decided
    FROM v_ticket_facts f
    WHERE created_month >= (SELECT strftime('%Y-%m', as_of, 'start of month', '-2 months') FROM snapshot)
    GROUP BY f.agent_id
)
SELECT e.agent_id, e.agent_name, e.department, e.seniority, e.assigned_workload AS monthly_plan,
       ROUND(COALESCE(r.tickets, 0) / 3.0, 1) AS avg_monthly_tickets,
       ROUND(100.0 * COALESCE(r.tickets, 0) / (3 * e.assigned_workload), 1) AS utilisation_pct,
       ROUND(100.0 * r.met / r.decided, 1) AS sla_pct,
       RANK() OVER (PARTITION BY e.department ORDER BY 1.0 * COALESCE(r.tickets, 0) / e.assigned_workload DESC) AS load_rank_in_dept
FROM employees e LEFT JOIN recent r USING (agent_id)
ORDER BY utilisation_pct DESC;
