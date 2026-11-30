"""Durable SQLite-only notification simulator. A terminal row is the simulated send."""

import json
import re
from datetime import datetime, timezone

from case_data import canonical_json
from communication_data import reference
from storage import open_database


class NotificationError(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def normalize_request(value):
    try:
        canonical_json(value)
        orders = value["orderIds"]
        valid = (
            all(nonblank(value[k]) for k in ("operationId", "incidentId", "customerId", "destination"))
            and isinstance(orders, list)
            and orders
            and all(nonblank(i) for i in orders)
            and len(set(orders)) == len(orders)
            and type(value["intendedAttempt"]) is int
            and 0 < value["intendedAttempt"] <= 2**53 - 1
            and value["channel"] == "email"
            and re.fullmatch(r"[^\s@]+@brfn\.example", value["destination"])
            and all(nonblank(value["message"][k]) for k in ("version", "purpose", "subject", "body"))
        )
        if valid:
            return {**value, "orderIds": sorted(orders), "message": dict(value["message"])}
    except (KeyError, TypeError, ValueError):
        pass
    raise NotificationError(
        "validationError", "A complete request with a fictional brfn.example destination is required."
    )


def terminal(operation_id, outcome, reason=None):
    return dict(
        operationId=operation_id,
        outcome=outcome,
        timestamp=datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        providerReference=reference("SIM", {"operationId": operation_id}) if outcome == "accepted" else None,
        reason=reason,
        simulated=True,
    )


class NotificationAdapter:
    def __init__(self, path):
        self.db = open_database(path)
        if self.db.execute("PRAGMA user_version").fetchone()[0] != 2:
            self.close()
            raise ValueError("Migrate the database before using the notification simulator.")

    def close(self):
        self.db.close()

    def invoke(self, raw, control="accepted"):
        request = normalize_request(raw)
        operation, encoded = request["operationId"], canonical_json(request)
        if control not in (
            "accepted",
            "failed",
            "serviceUnavailable",
            "acceptanceUnknown",
            "interruptBeforeCommit",
            "interruptAfterCommit",
        ):
            raise NotificationError("validationError", "Unknown simulator control.")
        result = terminal(
            operation,
            "failed" if control == "failed" else "accepted",
            "Controlled local contact failure." if control == "failed" else None,
        )
        now = result["timestamp"]
        deferred = None
        self.db.execute("BEGIN IMMEDIATE")
        with self.db:
            row = self.db.execute(
                "SELECT * FROM notification_operations WHERE operation_id=?", (operation,)
            ).fetchone()
            if row and (row["request_json"] != encoded or row["incident_id"] != request["incidentId"]):
                raise NotificationError(
                    "operationConflict", "The operation identity already has different frozen content."
                )
            if not row:
                self.db.execute(
                    "INSERT INTO notification_operations VALUES (?, ?, ?, 'prepared', NULL, ?)",
                    (operation, request["incidentId"], encoded, now),
                )
            if row and row["state"] == "terminal":
                result, outcome = json.loads(row["result_json"]), "replay"
            elif (row and row["state"] == "unknown") or control == "acceptanceUnknown":
                self.db.execute(
                    "UPDATE notification_operations SET state='unknown' WHERE operation_id=?", (operation,)
                )
                outcome = "acceptanceUnknown"
                deferred = NotificationError(
                    outcome, "Explicit reconciliation is required for the original operation."
                )
            elif control == "serviceUnavailable":
                outcome = "serviceUnavailable"
                deferred = NotificationError(outcome, "The simulator is unavailable before acceptance.")
            else:
                outcome = result["outcome"]
                self.db.execute(
                    "UPDATE notification_operations SET state='terminal', result_json=? WHERE operation_id=?",
                    (canonical_json(result), operation),
                )
            self.db.execute(
                "INSERT INTO notification_invocations(operation_id,timestamp,outcome) VALUES (?,?,?)",
                (operation, now, outcome),
            )
            if control == "interruptBeforeCommit" and outcome != "replay":
                raise NotificationError(
                    "serviceUnavailable", "Controlled interruption before durable commit."
                )
        if control == "interruptAfterCommit" and outcome != "replay":
            raise NotificationError(
                "acceptanceUnknown", "Controlled interruption after commit. Retry the original identity."
            )
        if deferred:
            raise deferred
        return result

    def unresolved(self, incident_id):
        return [
            r[0]
            for r in self.db.execute(
                "SELECT operation_id FROM notification_operations WHERE incident_id=? AND state='unknown'",
                (incident_id,),
            )
        ]

    def reconcile(self, operation_id, outcome, evidence):
        if (
            not isinstance(evidence, dict)
            or not nonblank(evidence.get("explanation"))
            or outcome not in ("accepted", "failed")
        ):
            raise ValueError("A terminal outcome and reconciliation explanation are required.")
        details = canonical_json(evidence)
        result = terminal(
            operation_id, outcome, "Explicitly reconciled fictional failure." if outcome == "failed" else None
        )
        self.db.execute("BEGIN IMMEDIATE")
        with self.db:
            changed = self.db.execute(
                "UPDATE notification_operations SET state='terminal',result_json=? WHERE operation_id=? AND state='unknown'",
                (canonical_json(result), operation_id),
            )
            if changed.rowcount != 1:
                raise ValueError("Only an unknown simulated operation can be explicitly reconciled.")
            self.db.execute(
                "INSERT INTO notification_invocations(operation_id,timestamp,outcome,details_json) VALUES (?,?,'reconciled',?)",
                (operation_id, result["timestamp"], details),
            )
        return result
