-- Q: How much capacity would bring each team to a healthy 90% load, and who could lend it?
--    Uses average monthly volume over the last 6 months.
--    Positive gap = short of capacity. Negative gap = room to lend.
WITH vol AS (
    SELECT department, COUNT(*) / 6.0 AS monthly_tickets
    FROM v_ticket_facts
    WHERE created_month >= (SELECT strftime('%Y-%m', as_of, 'start of month', '-5 months') FROM snapshot)
    GROUP BY department
), cap AS (
    SELECT department, COUNT(*) AS agents, SUM(assigned_workload) AS monthly_plan FROM employees GROUP BY department
)
SELECT department, agents, monthly_plan, ROUND(monthly_tickets, 1) AS monthly_tickets,
       ROUND(100.0 * monthly_tickets / monthly_plan, 1) AS utilisation_pct,
       ROUND(monthly_tickets / 0.90 - monthly_plan, 1) AS capacity_gap_tickets,
       ROUND((monthly_tickets / 0.90 - monthly_plan) / (1.0 * monthly_plan / agents), 1) AS capacity_gap_agents
FROM vol JOIN cap USING (department) ORDER BY capacity_gap_tickets DESC;
