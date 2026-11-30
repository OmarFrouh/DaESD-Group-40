"""SQLite case history shared by the two worker implementations."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from case_data import MAX_REVISION, canonical_json, nonblank, parse_handover_input, revision

RECORD_OWNERS = {
    "report": "A", "investigation": "A", "containment": "A", "lookup": "A", "evidence": "A",
    "notificationResults": "B", "notificationAttempt": "B", "followUp": "B",
    "reviewDecision": "B", "furtherWork": "B",
}


class StaleRevisionError(ValueError):
    pass


class OperationConflictError(ValueError):
    pass


def open_database(path, read_only=False):
    path = Path(path).resolve()
    if not path.exists():
        raise FileNotFoundError("Database is missing. Run db:init with an explicit profile first.")
    uri = path.as_uri() + ("?mode=ro" if read_only else "?mode=rw")
    db = sqlite3.connect(uri, uri=True, timeout=5, isolation_level=None)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys = ON")
        if (db.execute("PRAGMA application_id").fetchone()[0] != 1112688206
                or db.execute("PRAGMA user_version").fetchone()[0] not in (1, 2)):
            raise ValueError("Expected BRFN schema version 1 or 2; refusing an unrelated or uninitialised file.")
        return db
    except BaseException:
        db.close()
        raise


@contextmanager
def transaction(db, *, write=False):
    db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def _validate_change(change):
    for key in ("incidentId", "operationId", "changeKind"):
        nonblank(change.get(key), key)
    revision(change.get("expectedRevision"))
    if change.get("owner") not in ("A", "B"):
        raise ValueError("Expected owner A or B.")
    if not isinstance(change.get("records"), list):
        raise ValueError("records must be an array.")
    if "state" in change and change["state"] not in ("open", "closed"):
        raise ValueError("Invalid state.")
    for record in change["records"]:
        nonblank(record.get("recordId"), "recordId")
        if RECORD_OWNERS.get(record.get("kind")) != change["owner"]:
            raise ValueError("The record kind belongs to the other functionality.")
        if not isinstance(record.get("data"), dict):
            raise ValueError("Record data must be an object.")
        for link in record.get("links", []):
            nonblank(link.get("targetRecordId"), "targetRecordId")
            nonblank(link.get("relation"), "relation")


def insert_records(db, incident_id, saved_revision, records):
    for record in records:
        db.execute("INSERT INTO case_records VALUES (?, ?, ?, ?, ?, ?)",
                   (record["recordId"], incident_id, saved_revision, RECORD_OWNERS[record["kind"]],
                    record["kind"], canonical_json(record["data"])))
    for record in records:
        for link in record.get("links", []):
            db.execute("INSERT INTO case_record_links VALUES (?, ?, ?, ?)",
                       (incident_id, record["recordId"], link["targetRecordId"], link["relation"]))


class CaseStore:
    def __init__(self, path, read_only=False):
        self.db = open_database(path, read_only)

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def get_incident(self, incident_id):
        row = self.db.execute("SELECT * FROM incidents WHERE incident_id = ?", (incident_id,)).fetchone()
        if row is None:
            return None
        incident = parse_handover_input({
            "incidentId": row["incident_id"], "incidentRevision": row["revision"],
            "handoverMode": row["handover_mode"], "handover": json.loads(row["handover_json"]),
        })
        return {**incident, "state": row["state"]}

    def list_records(self, incident_id, kind=None):
        query = """SELECT record_id AS recordId, incident_id AS incidentId, revision, owner, kind,
                          data_json FROM case_records WHERE incident_id = ?"""
        params = [incident_id]
        if kind is not None:
            query += " AND kind = ?"
            params.append(kind)
        records = []
        for row in self.db.execute(query + " ORDER BY revision, record_id", params):
            record = dict(row)
            record["data"] = json.loads(record.pop("data_json"))
            records.append(record)
        return records

    def changes_since(self, incident_id, after_revision):
        return [dict(row) for row in self.db.execute(
            """SELECT revision, operation_id AS operationId FROM case_changes
               WHERE incident_id = ? AND revision > ? ORDER BY revision""", (incident_id, after_revision))]

    def get_product_orders(self, product_id):
        return [dict(row) for row in self.db.execute(
            """SELECT o.order_id AS orderId, o.customer_id AS customerId, c.email,
                      o.fulfilment_status AS fulfilmentStatus
               FROM order_items i JOIN orders o USING (order_id) JOIN customers c USING (customer_id)
               WHERE i.product_id = ? ORDER BY o.order_id""", (product_id,))]

    def read_case(self, incident_id):
        with transaction(self.db):
            return self._snapshot(incident_id)

    def _snapshot(self, incident_id):
        incident = self.get_incident(incident_id)
        if incident is None:
            return None
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        product_id = incident["handover"]["productId"]
        product = self.db.execute("""SELECT product_id AS productId, producer_id AS producerId,
                                  sale_status AS saleStatus FROM products WHERE product_id = ?""",
                                  (product_id,)).fetchone()
        links = self.db.execute("""SELECT source_record_id AS sourceRecordId,
                                target_record_id AS targetRecordId, relation FROM case_record_links
                                WHERE incident_id = ? ORDER BY source_record_id, target_record_id, relation""",
                                (incident_id,))
        journal = []
        if version >= 2:
            for row in self.db.execute("""SELECT operation_id, state, request_json, result_json
                                       FROM notification_operations WHERE incident_id = ? ORDER BY operation_id""",
                                       (incident_id,)):
                journal.append({"operationId": row["operation_id"], "state": row["state"],
                                "request": json.loads(row["request_json"]),
                                "result": None if row["result_json"] is None else json.loads(row["result_json"])})
        return {"incident": incident, "records": self.list_records(incident_id),
                "links": [dict(row) for row in links], "product": dict(product) if product else None,
                "orders": self.get_product_orders(product_id), "schemaVersion": version, "journal": journal}

    def save_change(self, change, validate=None):
        _validate_change(change)
        request = canonical_json(change)
        incident_id = change["incidentId"]
        record_ids = [record["recordId"] for record in change["records"]]
        with transaction(self.db, write=True):
            incident = self.get_incident(incident_id)
            if incident is None:
                raise ValueError("Incident not found.")
            current = incident["incidentRevision"]
            prior = self.db.execute("SELECT * FROM case_changes WHERE operation_id = ?",
                                    (change["operationId"],)).fetchone()
            if prior:
                if prior["incident_id"] != incident_id or prior["request_json"] != request:
                    raise OperationConflictError("Operation ID was already used for different data.")
                return {"savedRevision": prior["revision"], "currentRevision": current,
                        "recordIds": record_ids, "replayed": True}
            if current != change["expectedRevision"]:
                raise StaleRevisionError("Expected revision does not match the saved case.")
            if current == MAX_REVISION:
                raise ValueError("Revision limit reached.")
            if validate is not None and validate(self._snapshot(incident_id)) is not None:
                raise ValueError("Case validation must be synchronous and return no value.")
            handover = self._validate_listing(change, incident)
            saved = current + 1
            updated = self.db.execute("""UPDATE incidents SET revision = ?, handover_json = ?, state = ?
                                      WHERE incident_id = ? AND revision = ?""",
                                      (saved, canonical_json(handover), change.get("state", incident["state"]),
                                       incident_id, current))
            if updated.rowcount != 1:
                raise StaleRevisionError("Concurrent case change.")
            timestamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
            self.db.execute("INSERT INTO case_changes VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (incident_id, saved, change["operationId"], change["owner"], change["changeKind"],
                             request, timestamp))
            insert_records(self.db, incident_id, saved, change["records"])
            return {"savedRevision": saved, "currentRevision": saved, "recordIds": record_ids, "replayed": False}

    def _validate_listing(self, change, incident):
        previous = incident["handover"]
        handover = parse_handover_input({**incident, "handover": change.get("handover", previous)})["handover"]
        if change["owner"] == "B":
            for key in ("productId", "producerId", "orderLookupStatus", "orderLinks", "riskFinding",
                        "findings", "evidenceReferences", "saleStatus"):
                if handover[key] != previous[key]:
                    raise ValueError(f"B cannot change {key}.")
        product_id = handover["productId"]
        if "productSaleStatus" in change:
            status = change["productSaleStatus"]
            if change["owner"] != "A" or not product_id or handover["saleStatus"] != status:
                raise ValueError("Invalid A-owned listing change.")
            updated = self.db.execute("UPDATE products SET sale_status = ? WHERE product_id = ?", (status, product_id))
            if updated.rowcount != 1:
                raise ValueError("Listing product not found.")
        if product_id:
            product = self.db.execute("SELECT sale_status FROM products WHERE product_id = ?", (product_id,)).fetchone()
            if product and product[0] != handover["saleStatus"]:
                raise ValueError("Snapshot saleStatus differs from the actual listing.")
        return handover
