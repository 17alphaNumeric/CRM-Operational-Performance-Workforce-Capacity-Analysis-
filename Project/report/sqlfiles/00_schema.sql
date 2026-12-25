-- Four related tables. Dialect: SQLite 3.25+ (window functions).
PRAGMA foreign_keys = ON;

CREATE TABLE sla_targets (
    priority                TEXT PRIMARY KEY,
    priority_rank           INTEGER NOT NULL UNIQUE,
    target_resolution_hours REAL    NOT NULL CHECK (target_resolution_hours > 0),
    compliance_goal         REAL    NOT NULL CHECK (compliance_goal BETWEEN 0 AND 1)
);
CREATE TABLE customers (
    customer_id       TEXT PRIMARY KEY,
    industry          TEXT NOT NULL,
    customer_tier     TEXT NOT NULL,
    region            TEXT NOT NULL,
    registration_date TEXT NOT NULL
);
CREATE TABLE employees (
    agent_id          TEXT PRIMARY KEY,
    agent_name        TEXT NOT NULL,
    department        TEXT NOT NULL,
    seniority         TEXT NOT NULL,
    hire_date         TEXT NOT NULL,
    assigned_workload INTEGER NOT NULL CHECK (assigned_workload > 0)  -- planned tickets per month
);
CREATE TABLE support_tickets (
    ticket_id        TEXT PRIMARY KEY,
    customer_id      TEXT NOT NULL REFERENCES customers(customer_id),
    agent_id         TEXT NOT NULL REFERENCES employees(agent_id),
    category         TEXT NOT NULL,
    channel          TEXT NOT NULL,
    priority         TEXT NOT NULL REFERENCES sla_targets(priority),
    status           TEXT NOT NULL CHECK (status IN ('Open','In Progress','Pending Customer','Resolved','Closed')),
    created_at       TEXT NOT NULL,
    resolved_at      TEXT,
    resolution_hours REAL,
    csat_score       INTEGER CHECK (csat_score BETWEEN 1 AND 5),
    CHECK ((resolved_at IS NULL) = (status IN ('Open','In Progress','Pending Customer'))),
    CHECK (resolved_at IS NULL OR resolved_at >= created_at)
);
CREATE INDEX ix_tickets_created  ON support_tickets(created_at);
CREATE INDEX ix_tickets_agent    ON support_tickets(agent_id);
CREATE INDEX ix_tickets_customer ON support_tickets(customer_id);

-- One row: the moment the data is "as of". Open-ticket age is measured to here.
CREATE TABLE snapshot (as_of TEXT NOT NULL);
