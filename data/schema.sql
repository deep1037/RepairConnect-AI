-- Compatible with PostgreSQL 16 and the local SQLite demonstration.
CREATE TABLE IF NOT EXISTS metadata (name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS customers (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, language TEXT NOT NULL,
    do_not_call INTEGER NOT NULL DEFAULT 0 CHECK (do_not_call IN (0,1))
);
CREATE TABLE IF NOT EXISTS technicians (id TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS visits (
    id TEXT PRIMARY KEY, customer_id TEXT NOT NULL REFERENCES customers(id),
    appliance TEXT NOT NULL, service_day TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('pending','confirmed','cancelled','human_review','waitlist_assigned')),
    problem TEXT, landmark TEXT, preferred_slot TEXT, reason TEXT
);
CREATE TABLE IF NOT EXISTS waiting_list (
    id TEXT PRIMARY KEY, customer_id TEXT NOT NULL REFERENCES customers(id),
    appliance TEXT NOT NULL, service_day TEXT NOT NULL, preferred_slot TEXT NOT NULL,
    priority INTEGER NOT NULL, status TEXT NOT NULL CHECK(status IN ('waiting','assigned')),
    assigned_visit TEXT REFERENCES visits(id)
);
CREATE TABLE IF NOT EXISTS schedule (
    technician_id TEXT NOT NULL REFERENCES technicians(id), service_day TEXT NOT NULL,
    slot TEXT NOT NULL CHECK(slot IN ('09:00','11:00','14:00','16:00')),
    visit_id TEXT NOT NULL UNIQUE REFERENCES visits(id),
    PRIMARY KEY(technician_id,service_day,slot)
);
CREATE TABLE IF NOT EXISTS call_responses (
    run_id TEXT PRIMARY KEY, visit_id TEXT NOT NULL REFERENCES visits(id),
    received_at TEXT NOT NULL, raw_key TEXT NOT NULL, raw_details TEXT NOT NULL,
    intent TEXT NOT NULL, outcome TEXT NOT NULL, reason TEXT NOT NULL
);
-- Transactional outbox: ensures Mongo writes can be retried after SQL commits.
CREATE TABLE IF NOT EXISTS audit_outbox (
    run_id TEXT PRIMARY KEY REFERENCES call_responses(run_id),
    payload TEXT NOT NULL, delivered INTEGER NOT NULL DEFAULT 0
);
