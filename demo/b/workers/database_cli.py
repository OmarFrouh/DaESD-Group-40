"""Initialise, inspect and migrate a local BRFN SQLite database."""
import argparse
import json
import os
import sqlite3
import sys
import uuid
from contextlib import closing
from pathlib import Path

from case_data import canonical_json, parse_handover_input
from communication_data import concern_key
from storage import insert_records, open_database, transaction

DEMO_ROOT = Path(__file__).resolve().parents[2]
DATABASE = DEMO_ROOT / "database"
DATA = DEMO_ROOT / "b/examples/demo-data"
PROFILES = {p["profileId"]: p for p in json.loads((DATA / "scenario-profiles.json").read_text(encoding="utf-8"))["profiles"]}
PROFILE_IDS = ["catalog", *PROFILES]


def _apply_sql(db, path):
    # Connection.executescript commits pending work. Run complete statements
    # individually so even a trigger definition stays inside our transaction.
    statement = ""
    for line in path.read_text(encoding="utf-8").splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            db.execute(statement)
            statement = ""
    if statement.strip():
        db.execute(statement)


def _verify_integrity(db):
    if ([row[0] for row in db.execute("PRAGMA integrity_check")] != ["ok"]
            or db.execute("PRAGMA foreign_key_check").fetchone() is not None):
        raise ValueError("Database integrity checks failed.")


def migrate_database(db):
    with transaction(db, write=True):
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if db.execute("PRAGMA application_id").fetchone()[0] != 1112688206:
            raise ValueError("Expected a BRFN database.")
        if version == 1:
            _apply_sql(db, DATABASE / "migrations/002-notification-journal.sql")
        elif version != 2:
            raise ValueError("Only BRFN schema versions 1 and 2 are supported.")
        _verify_integrity(db)


def _baseline_records(incident, profile):
    h = incident["handover"]
    incident_id = incident["incidentId"]
    records = []

    def add(record_id, kind, data, links=()):
        records.append({"recordId": record_id, "kind": kind, "data": {**data, "fictionalSeed": True},
                        "links": links})

    findings = {k: h[k] for k in ("riskFinding", "findings", "uncertainties")}
    add(f"REPORT-{incident_id}", "report", {"productId": h["productId"],
        "description": "Fictional report for standalone component testing."})
    add(f"INVESTIGATION-{incident_id}", "investigation", findings)
    for ref in h["evidenceReferences"]:
        add(ref, "evidence", findings)
    if h["orderLookupStatus"] != "notRun":
        add(f"LOOKUP-{incident_id}", "lookup", {"productId": h["productId"], "status": h["orderLookupStatus"],
                                                "orderLinks": h["orderLinks"]})
    if h["saleStatus"] == "suspended":
        add(f"CONTAINMENT-{incident_id}", "containment", {"productId": h["productId"], "action": "suspended",
                                                       "reason": h["findings"]})
    result_ref = profile["requiredPriorNotificationResultsRef"]
    if result_ref:
        concern = concern_key(h)
        add(result_ref, "notificationResults", {
            "productId": h["productId"], "concernKey": concern, "scope": "inputAndHistoryLoadingOnly",
            "description": "Fictional provider acceptance only. Contact-completion policy is unresolved; not closure evidence."})
        for recipient in profile["expectedRecipients"]:
            customer = recipient["customerId"]
            attempt_id = f"ATTEMPT-{incident_id}-{customer}"
            add(attempt_id, "notificationAttempt", {
                **recipient, "operationId": f"seed:{incident_id}:initial:v1:{customer}", "purpose": "incidentConcern",
                "messageVersion": 1, "concernKey": concern, "intendedAttempt": 1,
                "attemptedAt": "2026-01-01T11:00:00.000Z", "channel": "email", "status": "accepted",
                "providerReference": f"FICTIONAL-{attempt_id}",
            }, [{"targetRecordId": result_ref, "relation": "notificationResults"}])
    return records


def _seed_profile(db, profile):
    incident = parse_handover_input(json.loads((DATA / profile["inputFile"]).read_text(encoding="utf-8")))
    h = incident["handover"]
    for override in profile["orderProductOverrides"]:
        order = override["orderId"]
        db.execute("DELETE FROM order_items WHERE order_id = ?", (order,))
        db.executemany("INSERT INTO order_items VALUES (?, ?)", [(order, p) for p in override["productIds"]])
    db.execute("UPDATE products SET sale_status = ? WHERE product_id = ?", (h["saleStatus"], h["productId"]))
    incident_id, baseline = incident["incidentId"], incident["incidentRevision"]
    db.execute("INSERT INTO incidents VALUES (?, ?, ?, ?, ?)",
               (incident_id, baseline, "open", incident["handoverMode"], canonical_json(h)))
    profile_id = profile["profileId"]
    db.execute("INSERT INTO case_changes VALUES (?, ?, ?, ?, ?, ?, ?)",
               (incident_id, baseline, f"seed:{profile_id}", "seed", "fictionalBaseline",
                canonical_json({"profileId": profile_id, "input": incident}), "2026-01-01T12:00:00.000Z"))
    insert_records(db, incident_id, baseline, _baseline_records(incident, profile))


def create_demo_database(path, profile_id):
    if profile_id not in PROFILE_IDS:
        raise ValueError(f"Unknown profile. Choose {', '.join(PROFILE_IDS)}.")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(exist_ok=False)
    try:
        with closing(sqlite3.connect(path, isolation_level=None)) as db:
            db.execute("PRAGMA foreign_keys = ON")
            with transaction(db, write=True):
                _apply_sql(db, DATABASE / "schema.sql")
                _apply_sql(db, DATABASE / "seed.sql")
                db.execute("INSERT INTO demo_metadata VALUES ('profileId', ?)", (profile_id,))
                if profile_id != "catalog":
                    _seed_profile(db, PROFILES[profile_id])
                _verify_integrity(db)
            migrate_database(db)
    except BaseException:
        path.unlink()
        raise


def inspect_database(path):
    with closing(open_database(path, read_only=True)) as db, transaction(db):
        def rows(sql):
            return [dict(row) for row in db.execute(sql)]
        integrity = rows("PRAGMA integrity_check")
        return {
            "databasePath": str(Path(path).resolve()), "metadata": rows("SELECT * FROM demo_metadata ORDER BY key"),
            "incidents": rows("SELECT incident_id, revision, state, handover_mode FROM incidents"),
            "recordCounts": rows("SELECT kind, count(*) AS count FROM case_records GROUP BY kind"),
            "integrity": integrity[0], "integrityErrors": [r for r in integrity if r["integrity_check"] != "ok"],
            "foreignKeyErrors": rows("PRAGMA foreign_key_check"),
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("init", "inspect", "migrate"):
        sub = commands.add_parser(command, allow_abbrev=False)
        sub.add_argument("--path", type=Path)
        if command == "init":
            sub.add_argument("--profile", required=True, choices=PROFILE_IDS)
    args = parser.parse_args(argv)
    raw_path = os.getenv("BRFN_DB_PATH", "./.local/data/brfn-demo.sqlite")
    if args.path is None and not raw_path.strip():
        parser.error("BRFN_DB_PATH must not be blank.")
    path = (args.path if args.path is not None else DEMO_ROOT / raw_path).resolve()
    if args.command == "init":
        create_demo_database(path, args.profile)
    if args.command == "migrate":
        with closing(open_database(path)) as db:
            backup_path = None
            if db.execute("PRAGMA user_version").fetchone()[0] == 1:
                backup_path = f"{path}.before-v2-{uuid.uuid4()}.sqlite"
                with closing(sqlite3.connect(backup_path)) as backup:
                    db.backup(backup)
            migrate_database(db)
            print(json.dumps({"migration": "schema version 2", "backupPath": backup_path}))
    result = inspect_database(path)
    print(json.dumps(result, indent=2))
    return int(bool(result["integrityErrors"] or result["foreignKeyErrors"]))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, sqlite3.Error) as error:
        sys.exit(str(error))
