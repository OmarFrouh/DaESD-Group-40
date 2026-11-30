"""Publish a fictional producer reply for a saved report on local Camunda 8 Run."""

import argparse
import os
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from run_a_worker import DEFAULT_URL, Camunda, open_database


def store_reply(db, request_id, response_id, details):
    db.execute("BEGIN IMMEDIATE")
    try:
        db.execute("""
            INSERT INTO producer_inbox (response_id, request_id, details)
            VALUES (?, ?, ?) ON CONFLICT (response_id) DO NOTHING
        """, (response_id, request_id, details))
        stored = db.execute("SELECT request_id, details FROM producer_inbox WHERE response_id = ?", (response_id,)).fetchone()
        if tuple(stored) != (request_id, details):
            raise ValueError("Response reference already belongs to a different reply")
        db.commit()
    except BaseException:
        db.rollback()
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report_id")
    parser.add_argument("--response-id", help="Reuse the same ID when retrying publication")
    parser.add_argument("--request-id", help="Choose the original request if the report has more than one")
    parser.add_argument("--url", default=os.environ.get("CAMUNDA_REST_ADDRESS", DEFAULT_URL))
    args = parser.parse_args()
    if not os.environ.get("BRFN_DB_PATH"):
        parser.error("Set BRFN_DB_PATH to the initialized SQLite file")

    evidence_ref = args.response_id or f"EVIDENCE-DEMO-{uuid4().hex}"
    details = "Fictional quality inspection confirmed a packaging seal defect on the affected batch."
    with closing(open_database(Path(os.environ["BRFN_DB_PATH"]).resolve())) as db:
        requests = db.execute("""
            SELECT e.request_id, e.correlation_key
            FROM evidence_requests e JOIN a_incident_processes r USING (incident_id)
            WHERE r.report_id = ? AND e.status IN ('sent', 'answered')
            AND (? IS NULL OR e.request_id = ?)
        """, (args.report_id, args.request_id, args.request_id)).fetchall()
        if len(requests) != 1:
            parser.error("Expected one matching sent request. Use --request-id if there are several.")
        store_reply(db, requests[0]["request_id"], evidence_ref, details)

    print(f"Saved producer response {evidence_ref}", flush=True)
    result = Camunda(args.url).request("POST", "/messages/publication", {
        "name": "BRFN.ProducerEvidence",
        "correlationKey": requests[0]["correlation_key"],
        "messageId": evidence_ref,
        "timeToLive": 30000,
        "variables": {
            "responseId": evidence_ref,
            "producerEvidence": details,
        },
    })
    print(f"Published {evidence_ref} as Camunda message {result['messageKey']}")


if __name__ == "__main__":
    main()
