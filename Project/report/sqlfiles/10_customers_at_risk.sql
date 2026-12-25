-- Q: Which accounts are getting poor service? Last 6 months, at least 10 decided tickets.
WITH acct AS (
    SELECT customer_id, industry, customer_tier, COUNT(*) AS tickets,
           SUM(sla_status = 'Breached') AS breached, SUM(sla_status <> 'Pending') AS decided,
           ROUND(AVG(csat_score), 2) AS avg_csat, SUM(is_open) AS open_tickets
    FROM v_ticket_facts
    WHERE created_month >= (SELECT strftime('%Y-%m', as_of, 'start of month', '-5 months') FROM snapshot)
    GROUP BY customer_id, industry, customer_tier
)
SELECT customer_id, industry, customer_tier, tickets, breached,
       ROUND(100.0 * breached / decided, 1) AS breach_pct, avg_csat, open_tickets,
       DENSE_RANK() OVER (ORDER BY 1.0 * breached / decided DESC) AS risk_rank
FROM acct WHERE decided >= 10 ORDER BY risk_rank, tickets DESC LIMIT 15;
