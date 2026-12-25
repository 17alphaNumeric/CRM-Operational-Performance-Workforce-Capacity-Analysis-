-- Q: Which open tickets need action first? Most overdue relative to target at the top.
SELECT ticket_id, priority, status, department, agent_name, customer_id, customer_tier, created_at,
       ROUND(elapsed_hours / 24, 1) AS age_days,
       ROUND(elapsed_hours - target_resolution_hours, 1) AS hours_past_target, sla_status
FROM v_ticket_facts WHERE is_open = 1
ORDER BY (sla_status = 'Breached') DESC, priority_rank, elapsed_hours DESC;
