-- BRFN shared demonstration store, schema version 1. SQLite 3.37+.
-- Enable foreign_keys on EVERY connection. Apply to a new database only.
PRAGMA foreign_keys = ON;
PRAGMA application_id = 1112688206; -- ASCII BRFN
PRAGMA user_version = 1;

CREATE TABLE demo_metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
) STRICT;

CREATE TABLE producers (
    producer_id TEXT PRIMARY KEY,
    name TEXT NOT NULL
) STRICT;

CREATE TABLE products (
    product_id TEXT PRIMARY KEY,
    producer_id TEXT NOT NULL REFERENCES producers(producer_id),
    name TEXT NOT NULL,
    sale_status TEXT NOT NULL CHECK (sale_status IN ('available', 'suspended', 'unknown'))
) STRICT;

CREATE TABLE customers (
    customer_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT
) STRICT;

CREATE TABLE orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers(customer_id),
    fulfilment_status TEXT
) STRICT;

CREATE TABLE order_items (
    order_id TEXT NOT NULL REFERENCES orders(order_id),
    product_id TEXT NOT NULL REFERENCES products(product_id),
    PRIMARY KEY (order_id, product_id)
) STRICT;
CREATE INDEX order_items_product ON order_items(product_id, order_id);

-- Handover references may be unavailable/unknown: preserve them in JSON rather
-- than inventing catalog rows. Workers must validate the snapshot against records.
CREATE TABLE incidents (
    incident_id TEXT PRIMARY KEY CHECK (length(trim(incident_id)) > 0),
    revision INTEGER NOT NULL CHECK (revision BETWEEN 1 AND 9007199254740991),
    state TEXT NOT NULL CHECK (state IN ('open', 'closed')),
    handover_mode TEXT NOT NULL CHECK (handover_mode IN ('communicationAndReview', 'reviewOnly')),
    handover_json TEXT NOT NULL CHECK (json_valid(handover_json) AND json_type(handover_json) = 'object'),
    FOREIGN KEY (incident_id, revision) REFERENCES case_changes(incident_id, revision)
        DEFERRABLE INITIALLY DEFERRED
) STRICT;

CREATE TABLE case_changes (
    incident_id TEXT NOT NULL REFERENCES incidents(incident_id) DEFERRABLE INITIALLY DEFERRED,
    revision INTEGER NOT NULL CHECK (revision BETWEEN 1 AND 9007199254740991),
    operation_id TEXT NOT NULL UNIQUE CHECK (length(trim(operation_id)) > 0),
    owner TEXT NOT NULL CHECK (owner IN ('A', 'B', 'seed')),
    change_kind TEXT NOT NULL CHECK (length(trim(change_kind)) > 0),
    request_json TEXT NOT NULL CHECK (json_valid(request_json) AND json_type(request_json) = 'object'),
    created_at TEXT NOT NULL,
    PRIMARY KEY (incident_id, revision)
) STRICT;

-- Immutable, versioned records. Typed views below make ownership explicit.
-- Each kind's business payload is validated by its future worker, not by JSON
-- validity alone. This table does not grant review authority or prove delivery.
CREATE TABLE case_records (
    record_id TEXT PRIMARY KEY CHECK (length(trim(record_id)) > 0),
    incident_id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    owner TEXT NOT NULL CHECK (owner IN ('A', 'B')),
    kind TEXT NOT NULL,
    data_json TEXT NOT NULL CHECK (json_valid(data_json) AND json_type(data_json) = 'object'),
    UNIQUE (incident_id, record_id),
    FOREIGN KEY (incident_id, revision) REFERENCES case_changes(incident_id, revision),
    CHECK ((owner = 'A' AND kind IN ('report', 'investigation', 'containment', 'lookup', 'evidence'))
        OR (owner = 'B' AND kind IN ('notificationResults', 'notificationAttempt', 'followUp', 'reviewDecision', 'furtherWork')))
) STRICT;
CREATE INDEX case_records_history ON case_records(incident_id, kind, revision);

-- Composite foreign keys reject links into a different incident, even when the
-- target ID exists. Links are append-only alongside their source record.
CREATE TABLE case_record_links (
    incident_id TEXT NOT NULL,
    source_record_id TEXT NOT NULL,
    target_record_id TEXT NOT NULL,
    relation TEXT NOT NULL CHECK (length(trim(relation)) > 0),
    PRIMARY KEY (incident_id, source_record_id, target_record_id, relation),
    FOREIGN KEY (incident_id, source_record_id) REFERENCES case_records(incident_id, record_id),
    FOREIGN KEY (incident_id, target_record_id) REFERENCES case_records(incident_id, record_id)
) STRICT;

CREATE TRIGGER incident_revision_step BEFORE UPDATE ON incidents
WHEN NEW.incident_id != OLD.incident_id OR NEW.revision != OLD.revision + 1
BEGIN SELECT RAISE(ABORT, 'case updates must increment revision exactly once'); END;

CREATE TRIGGER record_change_owner BEFORE INSERT ON case_records
WHEN NOT EXISTS (SELECT 1 FROM case_changes c WHERE c.incident_id = NEW.incident_id
    AND c.revision = NEW.revision AND c.owner IN (NEW.owner, 'seed'))
BEGIN SELECT RAISE(ABORT, 'record owner does not match case change'); END;

CREATE TRIGGER changes_no_update BEFORE UPDATE ON case_changes
BEGIN SELECT RAISE(ABORT, 'case history is append-only'); END;
CREATE TRIGGER changes_no_delete BEFORE DELETE ON case_changes
BEGIN SELECT RAISE(ABORT, 'case history is append-only'); END;
CREATE TRIGGER records_no_update BEFORE UPDATE ON case_records
BEGIN SELECT RAISE(ABORT, 'case records are append-only'); END;
CREATE TRIGGER records_no_delete BEFORE DELETE ON case_records
BEGIN SELECT RAISE(ABORT, 'case records are append-only'); END;
CREATE TRIGGER links_no_update BEFORE UPDATE ON case_record_links
BEGIN SELECT RAISE(ABORT, 'record links are append-only'); END;
CREATE TRIGGER links_no_delete BEFORE DELETE ON case_record_links
BEGIN SELECT RAISE(ABORT, 'record links are append-only'); END;

CREATE VIEW reports AS SELECT * FROM case_records WHERE kind = 'report';
CREATE VIEW investigations AS SELECT * FROM case_records WHERE kind = 'investigation';
CREATE VIEW containment_records AS SELECT * FROM case_records WHERE kind = 'containment';
CREATE VIEW notification_attempts AS SELECT * FROM case_records WHERE kind = 'notificationAttempt';
CREATE VIEW follow_ups AS SELECT * FROM case_records WHERE kind = 'followUp';
CREATE VIEW review_decisions AS SELECT * FROM case_records WHERE kind = 'reviewDecision';
CREATE VIEW further_work_requests AS SELECT * FROM case_records WHERE kind = 'furtherWork';
