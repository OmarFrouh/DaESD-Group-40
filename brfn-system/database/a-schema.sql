-- Functionality A tables layered onto the existing BRFN SQLite v2 database.
-- The shared catalog, case records and notification journal are owned by the
-- common schema. These tables hold A's process identity and local operations.
BEGIN IMMEDIATE;

CREATE TABLE IF NOT EXISTS a_incident_processes (
    incident_id TEXT PRIMARY KEY REFERENCES incidents(incident_id),
    process_instance_key TEXT NOT NULL UNIQUE,
    report_id TEXT NOT NULL UNIQUE,
    sent_revision INTEGER,
    pending_work_ref TEXT,
    FOREIGN KEY (incident_id, sent_revision) REFERENCES case_changes(incident_id, revision),
    FOREIGN KEY (incident_id, pending_work_ref) REFERENCES case_records(incident_id, record_id),
    CHECK (sent_revision IS NULL OR pending_work_ref IS NULL)
) STRICT;

CREATE TABLE IF NOT EXISTS a_producer_contacts (
    producer_id TEXT PRIMARY KEY REFERENCES producers(producer_id),
    contact_address TEXT NOT NULL
) STRICT;

CREATE TABLE IF NOT EXISTS staff (
    username TEXT PRIMARY KEY NOT NULL,
    can_suspend INTEGER NOT NULL CHECK (can_suspend IN (0, 1)),
    can_review INTEGER NOT NULL CHECK (can_review IN (0, 1))
);

CREATE TABLE IF NOT EXISTS evidence_requests (
    request_id TEXT PRIMARY KEY NOT NULL,
    incident_id TEXT NOT NULL REFERENCES incidents,
    producer_id TEXT NOT NULL REFERENCES producers,
    correlation_key TEXT NOT NULL UNIQUE,
    questions TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('saved', 'sent', 'answered')),
    UNIQUE (incident_id, request_id)
);

CREATE TABLE IF NOT EXISTS producer_outbox (
    request_id TEXT PRIMARY KEY NOT NULL REFERENCES evidence_requests,
    recipient TEXT NOT NULL,
    sent_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS producer_inbox (
    response_id TEXT PRIMARY KEY NOT NULL,
    request_id TEXT NOT NULL REFERENCES evidence_requests,
    details TEXT NOT NULL CHECK (length(trim(details)) > 0),
    received_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    recorded_at TEXT
);

CREATE TABLE IF NOT EXISTS investigation_decisions (
    decision_ref TEXT PRIMARY KEY NOT NULL,
    incident_id TEXT NOT NULL REFERENCES incidents,
    author TEXT NOT NULL,
    owner TEXT NOT NULL,
    action TEXT NOT NULL,
    reason TEXT NOT NULL,
    recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Simulated messages A sends to people outside BRFN: the outcome reply and any
-- progress update to the original reporter, and the suspension notice to the
-- affected producer.
-- One message per purpose and subject, so a retried job cannot send twice.
CREATE TABLE IF NOT EXISTS a_outbound_messages (
    message_id TEXT PRIMARY KEY NOT NULL,
    incident_id TEXT NOT NULL REFERENCES incidents(incident_id),
    purpose TEXT NOT NULL CHECK (purpose IN ('reporterOutcome', 'reporterProgressUpdate', 'producerSuspensionNotice')),
    subject_ref TEXT NOT NULL CHECK (length(trim(subject_ref)) > 0),
    recipient_role TEXT NOT NULL CHECK (recipient_role IN ('administrator', 'customer', 'producer')),
    recipient_ref TEXT NOT NULL CHECK (length(trim(recipient_ref)) > 0),
    channel TEXT NOT NULL CHECK (channel = 'simulated'),
    body_json TEXT NOT NULL CHECK (json_valid(body_json) AND json_type(body_json) = 'object'),
    created_at TEXT NOT NULL,
    UNIQUE (purpose, subject_ref)
) STRICT;

CREATE TABLE IF NOT EXISTS worker_receipts (
    job_key TEXT PRIMARY KEY,
    process_instance_key TEXT NOT NULL,
    job_type TEXT NOT NULL,
    input_json TEXT NOT NULL CHECK (json_valid(input_json)),
    result_json TEXT NOT NULL CHECK (json_valid(result_json))
) STRICT;

COMMIT;
