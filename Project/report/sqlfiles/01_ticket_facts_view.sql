-- One row per ticket with every dimension joined and the SLA outcome decided once.
-- Met      resolved within target
-- Breached resolved late, OR still open and already past target
-- Pending  still open and within target (left out of compliance until it is decided)
-- Hours are elapsed clock hours (24x7), not business hours.
CREATE VIEW v_ticket_facts AS
WITH t AS (
    SELECT s.*, ROUND(COALESCE(s.resolution_hours,
                 (julianday(n.as_of) - julianday(s.created_at)) * 24), 2) AS elapsed_hours
    FROM support_tickets s CROSS JOIN snapshot n
)
SELECT t.ticket_id, t.created_at, t.resolved_at, substr(t.created_at, 1, 7) AS created_month,
       t.priority, p.priority_rank, t.status, t.category, t.channel,
       t.resolution_hours, t.elapsed_hours, p.target_resolution_hours, p.compliance_goal, t.csat_score,
       CASE WHEN t.resolved_at IS NULL THEN 1 ELSE 0 END AS is_open,
       CASE WHEN t.elapsed_hours > p.target_resolution_hours THEN 'Breached'
            WHEN t.resolved_at IS NOT NULL THEN 'Met'
            ELSE 'Pending' END AS sla_status,
       t.agent_id, e.agent_name, e.department, e.seniority, e.assigned_workload,
       t.customer_id, c.industry, c.customer_tier, c.region, c.registration_date
FROM t
JOIN sla_targets p ON p.priority = t.priority
JOIN employees   e ON e.agent_id = t.agent_id
JOIN customers   c ON c.customer_id = t.customer_id;
