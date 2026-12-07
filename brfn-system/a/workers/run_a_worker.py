"""Run the Functionality A worker against the local Camunda REST API."""

import argparse
import os
import signal
import sqlite3
import sys
import time
from pathlib import Path
from threading import Event

from functionality_a import AWorker, InvalidDecision
from init_a_storage import APPLICATION_ID, DATABASE, SHARED_VERSION
from publish_demo_reply import ProducerReplyWorker

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from camunda import Camunda, CamundaError, DEFAULT_URL


STORAGE_JOBS = {
    "brfn-incident-open", "brfn-evidence-request-save", "brfn-evidence-response-save",
    "brfn-evidence-gaps-save", "brfn-incident-save-assessment",
    "brfn-followup-decision-save", "brfn-incident-load-return",
}


def complete_job(client, worker, job):
    job_type = job["type"]
    key = str(job["jobKey"])
    process_key = str(job["processInstanceKey"])
    values = job["variables"]
    route = f"/jobs/{key}"
    staff_task = {
        "brfn-listing-suspend": ("ApproveRestriction", "approvedBy"),
        "brfn-incident-early-review-save": ("DecideEarlyClosure", "reviewedBy"),
        "brfn-followup-decision-save": ("ReviewFollowUp", "followUpAuthor"),
    }.get(job_type)
    if job_type == "brfn-incident-save-assessment":
        values = values | {"approvedBy": None}
        if (
            values.get("riskFinding") == "confirmed"
            and values.get("suspensionApproved") is False
            and values.get("approvedProductId")
            and values.get("restrictionReason")
        ):
            staff_task = ("ApproveRestriction", "approvedBy")
    if job_type in {"brfn-incident-verify-b-outcome", "brfn-incident-load-return"}:
        # These names come only from the completed user task, never from the process payload.
        values = values | {"reviewedBy": None}
        if job_type == "brfn-incident-verify-b-outcome" and values.get("correctedBReference"):
            staff_task = ("ResolveBContract", "reviewedBy")
        if job_type == "brfn-incident-load-return" and values.get("correctedReloadReference"):
            staff_task = ("RecoverReload", "reviewedBy")
    if staff_task:
        element_id, field = staff_task
        actor = None
        for _ in range(8):
            task = client.task(process_key, element_id, "COMPLETED")
            if job_type == "brfn-followup-decision-save":
                recovery = client.task(process_key, "RecoverFollowUpDecision", "COMPLETED")
                if recovery and (not task or recovery["completionDate"] > task["completionDate"]):
                    task = recovery
            if task:
                if "Authorization" in client.headers:
                    actor = client.completion_actor(task)
                if actor:
                    break
            time.sleep(0.25)
        if not actor:
            client.request("POST", route + "/failure", {
                "retries": max(0, job["retries"] - 1), "retryBackOff": 1000,
                "errorMessage": "Waiting for the authenticated staff task completion",
            })
            return
        values = values | {field: actor}

    try:
        result = worker.handle(job_type, values, key, process_key)
    except (InvalidDecision, sqlite3.Error) as error:
        code = None
        variables = {"recoveryError": str(error)}
        if job_type in worker.read_only and isinstance(error, sqlite3.Error):
            code = "LOOKUP_UNAVAILABLE"
            stage = job_type.removeprefix("brfn-").removesuffix("-lookup")
            variables.update(failedLookupStage=stage, orderLookupStatus="failed" if stage == "order" else "notRun")
        elif job_type in STORAGE_JOBS:
            code = "STORAGE_UNAVAILABLE"
        elif job_type == "brfn-producer-request-send":
            code = "PRODUCER_REQUEST_FAILED"
            variables["producerRequestStatus"] = "failed"
        elif job_type == "brfn-listing-suspend":
            code = "RESTRICTION_FAILED"
            variables["restrictionFailed"] = True
        if code:
            client.request("POST", route + "/error", {"errorCode": code, "errorMessage": str(error), "variables": variables})
        else:
            retries = max(0, job["retries"] - 1) if isinstance(error, sqlite3.Error) else 0
            client.request("POST", route + "/failure", {
                "retries": retries, "retryBackOff": 500, "errorMessage": str(error),
            })
        print(f"{process_key} {job_type}: {error}", flush=True)
        return

    client.request("POST", route + "/completion", {"variables": result})
    print(f"{process_key} {job_type}: completed", flush=True)


def open_database(path):
    db = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, isolation_level=None, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    if (db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID
        or db.execute("PRAGMA user_version").fetchone()[0] != SHARED_VERSION
        or not db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'a_incident_processes'").fetchone()):
        db.close()
        raise ValueError("Set BRFN_DB_PATH to the shared SQLite v2 database with A's tables installed.")
    # A's tables are created with IF NOT EXISTS, so this adds tables introduced since a rehearsal
    # database was prepared (such as a_outbound_messages) and leaves existing data unchanged.
    db.executescript((DATABASE / "a-schema.sql").read_text(encoding="utf-8"))
    upgrade_outbound_messages(db)
    return db


def upgrade_outbound_messages(db):
    """Rebuild a_outbound_messages in older rehearsal databases so it accepts progress updates.

    SQLite cannot change a CHECK constraint in place, so the table is copied into the current
    definition from a-schema.sql inside one transaction. Existing messages are kept. The check runs
    inside the write lock, so a second process opening the same database skips the rebuild."""
    schema = (DATABASE / "a-schema.sql").read_text(encoding="utf-8")
    start = schema.index("CREATE TABLE IF NOT EXISTS a_outbound_messages")
    create = schema[start:schema.index(") STRICT;", start) + len(") STRICT;")]
    db.execute("BEGIN IMMEDIATE")
    try:
        sql = db.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'a_outbound_messages'").fetchone()[0]
        if "reporterProgressUpdate" in sql:
            db.execute("COMMIT")
            return
        db.execute("ALTER TABLE a_outbound_messages RENAME TO a_outbound_messages_old")
        db.execute(create)
        db.execute("INSERT INTO a_outbound_messages SELECT * FROM a_outbound_messages_old")
        db.execute("DROP TABLE a_outbound_messages_old")
        db.execute("COMMIT")
    except BaseException:
        db.execute("ROLLBACK")
        raise


def complete_producer_reply_job(client, helper, job):
    job_type = job["type"]
    key = str(job["jobKey"])
    process_key = str(job["processInstanceKey"])
    route = f"/jobs/{key}"
    try:
        result = helper.handle(job_type, job["variables"])
    except (ValueError, sqlite3.Error, CamundaError) as error:
        retries = max(0, job["retries"] - 1) if isinstance(error, (sqlite3.Error, CamundaError)) else 0
        client.request("POST", route + "/failure", {
            "retries": retries, "retryBackOff": 1000, "errorMessage": str(error),
        })
        print(f"{process_key} {job_type}: {error}", flush=True)
        return
    client.request("POST", route + "/completion", {"variables": result})
    print(f"{process_key} {job_type}: completed", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--definition-key", required=True, help="Functionality A deployment to process")
    parser.add_argument("--producer-reply-definition-key", help="Supporting BRFN_ProducerReply deployment to process")
    parser.add_argument("--url", default=os.environ.get("CAMUNDA_REST_ADDRESS", DEFAULT_URL))
    parser.add_argument("--b-process-id", default="BRFN_FunctionalityB")
    parser.add_argument("--early-closure-policy", choices=("pending", "reviewInA", "reviewInB"), default="reviewInA")
    args = parser.parse_args()
    if not os.environ.get("BRFN_DB_PATH"):
        parser.error("Set BRFN_DB_PATH to the initialized SQLite file")
    if os.environ.get("CAMUNDA_AUTH_STRATEGY") != "BASIC":
        parser.error("Set CAMUNDA_AUTH_STRATEGY=BASIC to verify authenticated staff task completion")

    client = Camunda(args.url)
    db = open_database(Path(os.environ["BRFN_DB_PATH"]).resolve())
    worker = AWorker(db, args.b_process_id, args.early_closure_policy)
    producer_reply = ProducerReplyWorker(db, client)
    print(f"A worker watching definition {args.definition_key}", flush=True)
    if args.producer_reply_definition_key:
        print(f"Producer reply helper watching definition {args.producer_reply_definition_key}", flush=True)
    stop = Event()
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda *_: stop.set())
    try:
        while not stop.is_set():
            for job_type in worker.handlers:
                if stop.is_set():
                    break
                try:
                    for job in client.activate(job_type):
                        if str(job["processDefinitionKey"]) == args.definition_key:
                            complete_job(client, worker, job)
                except CamundaError as error:
                    print(f"{job_type}: {error}", flush=True)
                    stop.wait(1)
            for job_type in producer_reply.handlers:
                if stop.is_set():
                    break
                try:
                    for job in client.activate(job_type):
                        if (not args.producer_reply_definition_key
                                or str(job["processDefinitionKey"]) == args.producer_reply_definition_key):
                            complete_producer_reply_job(client, producer_reply, job)
                except CamundaError as error:
                    print(f"{job_type}: {error}", flush=True)
                    stop.wait(1)
            stop.wait(0.25)
    finally:
        db.close()


if __name__ == "__main__":
    main()
