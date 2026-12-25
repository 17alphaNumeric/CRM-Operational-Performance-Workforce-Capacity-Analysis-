-- Q: How did the latest month compare with the month before?
WITH monthly AS (
    SELECT created_month,
           COUNT(*) AS tickets,
           ROUND(100.0 * SUM(sla_status = 'Met') / NULLIF(SUM(sla_status <> 'Pending'), 0), 1) AS sla_pct,
           ROUND(AVG(resolution_hours), 1) AS avg_resolution_hours,
           ROUND(AVG(csat_score), 2) AS avg_csat
    FROM v_ticket_facts GROUP BY created_month
), compared AS (
    SELECT *, LAG(tickets) OVER w AS prev_tickets, LAG(sla_pct) OVER w AS prev_sla_pct,
           LAG(avg_resolution_hours) OVER w AS prev_avg_hours, LAG(avg_csat) OVER w AS prev_csat
    FROM monthly WINDOW w AS (ORDER BY created_month)
)
SELECT * FROM compared ORDER BY created_month DESC LIMIT 1;
