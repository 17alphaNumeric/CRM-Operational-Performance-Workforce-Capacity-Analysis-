-- Q: Where exactly are breaches concentrated? (last 6 months)
SELECT department, priority, COUNT(*) AS tickets, SUM(sla_status = 'Breached') AS breached,
       ROUND(100.0 * SUM(sla_status = 'Met') / NULLIF(SUM(sla_status <> 'Pending'), 0), 1) AS sla_pct
FROM v_ticket_facts
WHERE created_month >= (SELECT strftime('%Y-%m', as_of, 'start of month', '-5 months') FROM snapshot)
GROUP BY department, priority, priority_rank
ORDER BY department, priority_rank;
