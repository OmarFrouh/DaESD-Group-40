-- Additive technical journal only. No incident revision or case record changes.
CREATE TABLE notification_operations (
    operation_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL REFERENCES incidents(incident_id),
    request_json TEXT NOT NULL CHECK (json_valid(request_json) AND json_type(request_json) = 'object'),
    state TEXT NOT NULL CHECK (state IN ('prepared', 'unknown', 'terminal')),
    result_json TEXT CHECK (result_json IS NULL OR (json_valid(result_json) AND json_type(result_json) = 'object')),
    created_at TEXT NOT NULL,
    CHECK ((state = 'terminal') = (result_json IS NOT NULL))
) STRICT;
CREATE TABLE notification_invocations (
    invocation_id INTEGER PRIMARY KEY,
    operation_id TEXT NOT NULL REFERENCES notification_operations(operation_id),
    timestamp TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK (outcome IN ('accepted', 'failed', 'replay', 'serviceUnavailable', 'acceptanceUnknown', 'reconciled')),
    details_json TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(details_json) AND json_type(details_json) = 'object')
) STRICT;
CREATE TRIGGER notification_request_immutable BEFORE UPDATE ON notification_operations
WHEN NEW.operation_id != OLD.operation_id OR NEW.incident_id != OLD.incident_id OR NEW.request_json != OLD.request_json
    OR NEW.created_at != OLD.created_at OR OLD.state = 'terminal'
BEGIN SELECT RAISE(ABORT, 'notification requests and terminal results are immutable'); END;
CREATE TRIGGER notification_operations_no_delete BEFORE DELETE ON notification_operations
BEGIN SELECT RAISE(ABORT, 'notification history is append-only'); END;
CREATE TRIGGER notification_invocations_no_update BEFORE UPDATE ON notification_invocations
BEGIN SELECT RAISE(ABORT, 'notification invocations are append-only'); END;
CREATE TRIGGER notification_invocations_no_delete BEFORE DELETE ON notification_invocations
BEGIN SELECT RAISE(ABORT, 'notification invocations are append-only'); END;
PRAGMA user_version = 2;
