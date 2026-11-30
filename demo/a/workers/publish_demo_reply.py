"""Publish a fictional producer reply for a saved report on local Camunda 8 Run."""

import argparse
import os
from contextlib import closing
from pathlib import Path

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


def select_request(db, report_id, request_id=None, response_id=None):
    """Select a pending request, or the original request for an explicit replay."""
    if response_id:
        original = db.execute("""
            SELECT e.request_id, e.correlation_key FROM producer_inbox i
            JOIN evidence_requests e USING (request_id)
            JOIN a_incident_processes a USING (incident_id)
            WHERE i.response_id = ? AND a.report_id = ?
            AND (? IS NULL OR e.request_id = ?)
        """, (response_id, report_id, request_id, request_id)).fetchone()
        if original:
            return original
    pending = db.execute("""
        SELECT e.request_id, e.correlation_key
        FROM evidence_requests e JOIN a_incident_processes a USING (incident_id)
        WHERE a.report_id = ? AND e.status = 'sent'
        AND (? IS NULL OR e.request_id = ?)
        ORDER BY e.request_id
    """, (report_id, request_id, request_id)).fetchall()
    if len(pending) == 1:
        return pending[0]
    if pending:
        refs = ", ".join(request["request_id"] for request in pending)
        raise ValueError(f"Several requests are waiting. Choose a request reference: {refs}")
    raise ValueError("No sent request is waiting for a reply for that report and request reference.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report_id")
    parser.add_argument("--response-id", help="Reuse the same ID when retrying publication")
    parser.add_argument("--request-id", help="Choose the original request if the report has more than one")
    parser.add_argument("--url", default=os.environ.get("CAMUNDA_REST_ADDRESS", DEFAULT_URL))
    args = parser.parse_args()
    if not os.environ.get("BRFN_DB_PATH"):
        parser.error("Set BRFN_DB_PATH to the initialized SQLite file")

    details = "Fictional quality inspection confirmed a packaging seal defect on the affected batch."
    with closing(open_database(Path(os.environ["BRFN_DB_PATH"]).resolve())) as db:
        try:
            request = select_request(db, args.report_id, args.request_id, args.response_id)
        except ValueError as error:
            parser.error(str(error))
        evidence_ref = args.response_id or f"EVIDENCE-DEMO-{request['request_id']}"
        store_reply(db, request["request_id"], evidence_ref, details)

    print(f"Saved producer response {evidence_ref}", flush=True)
    result = Camunda(args.url).request("POST", "/messages/publication", {
        "name": "BRFN.ProducerEvidence",
        "correlationKey": request["correlation_key"],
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
