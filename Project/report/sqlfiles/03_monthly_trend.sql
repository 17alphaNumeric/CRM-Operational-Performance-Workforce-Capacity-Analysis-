-- Q: Is service getting better or worse? Monthly volume, SLA and a 3-month rolling SLA
--    (weighted by ticket count, not an average of percentages).
WITH m AS (
    SELECT created_month, COUNT(*) AS tickets,
           SUM(sla_status = 'Met') AS met, SUM(sla_status <> 'Pending') AS decided
    FROM v_ticket_facts GROUP BY created_month
)
SELECT created_month, tickets, met, decided, ROUND(100.0 * met / decided, 1) AS sla_pct,
       ROUND(100.0 * SUM(met) OVER r / SUM(decided) OVER r, 1) AS sla_pct_rolling_3m
FROM m WINDOW r AS (ORDER BY created_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)
ORDER BY created_month;
