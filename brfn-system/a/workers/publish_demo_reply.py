"""Publish a fictional producer reply via CLI or the BRFN_ProducerReply Tasklist process."""

import argparse
import os
import sys
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from camunda import Camunda, DEFAULT_URL


DEFAULT_REPLY_DETAILS = "Fictional quality inspection confirmed a packaging seal defect on the affected batch."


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


def list_pending_requests(db):
    """Return waiting producer evidence requests newest-first for Tasklist pre-fill."""
    return db.execute("""
        SELECT e.request_id, e.incident_id, e.producer_id, e.correlation_key, e.questions,
               a.report_id
        FROM evidence_requests e
        JOIN a_incident_processes a USING (incident_id)
        LEFT JOIN producer_outbox o USING (request_id)
        WHERE e.status = 'sent'
        ORDER BY COALESCE(o.sent_at, '') DESC, e.rowid DESC
    """).fetchall()


def publish_reply(db, client, request_id, correlation_key, details, response_id=None):
    """Persist a producer reply to producer_inbox and publish BRFN.ProducerEvidence."""
    clean_details = details.strip() if isinstance(details, str) else ""
    if not clean_details:
        raise ValueError("Producer reply details must not be blank.")
    evidence_ref = (response_id or "").strip() or f"EVIDENCE-DEMO-{request_id}"
    store_reply(db, request_id, evidence_ref, clean_details)
    result = client.request("POST", "/messages/publication", {
        "name": "BRFN.ProducerEvidence",
        "correlationKey": correlation_key,
        "messageId": evidence_ref,
        "timeToLive": 30000,
        "variables": {
            "responseId": evidence_ref,
            "producerEvidence": clean_details,
        },
    })
    return {
        "publishedRequestId": request_id,
        "publishedResponseId": evidence_ref,
        "publishedMessageKey": str(result["messageKey"]),
    }


class ProducerReplyWorker:
    """Service-task handlers for the standalone BRFN_ProducerReply Tasklist process."""

    def __init__(self, db, client):
        self.db = db
        self.client = client
        self.handlers = {
            "brfn-producer-reply-load": self.load_pending,
            "brfn-producer-reply-publish": self.publish_from_task,
        }

    def handle(self, job_type, values):
        return self.handlers[job_type](values)

    def load_pending(self, values):
        pending = list_pending_requests(self.db)
        if not pending:
            return {
                "pendingFound": False,
                "pendingCount": 0,
                "pendingRequestList": "",
                "incidentId": None,
                "reportId": None,
                "requestId": None,
                "producerId": None,
                "requestedQuestions": None,
                "producerEvidence": DEFAULT_REPLY_DETAILS,
                "responseId": None,
                "statusNote": "No producer evidence request is currently waiting for a reply.",
            }
        latest = pending[0]
        summary_lines = [
            f"{row['request_id']} ({row['incident_id']} / {row['report_id']} / {row['producer_id']})"
            for row in pending
        ]
        count = len(pending)
        note = (
            f"Loaded the waiting request for {latest['incident_id']} ({latest['report_id']})."
            if count == 1
            else f"{count} requests are waiting; pre-filled the latest ({latest['request_id']})."
        )
        return {
            "pendingFound": True,
            "pendingCount": count,
            "pendingRequestList": "\n".join(summary_lines),
            "incidentId": latest["incident_id"],
            "reportId": latest["report_id"],
            "requestId": latest["request_id"],
            "producerId": latest["producer_id"],
            "requestedQuestions": latest["questions"],
            "producerEvidence": DEFAULT_REPLY_DETAILS,
            "responseId": None,
            "statusNote": note,
        }

    def publish_from_task(self, values):
        request_id = (values.get("requestId") or "").strip() if isinstance(values.get("requestId"), str) else ""
        if not request_id:
            raise ValueError("Supply a waiting producer request reference.")
        response_id = (values.get("responseId") or "").strip() if isinstance(values.get("responseId"), str) else ""
        row = None
        if response_id:
            row = self.db.execute("""
                SELECT e.request_id, e.correlation_key
                FROM producer_inbox i
                JOIN evidence_requests e USING (request_id)
                WHERE i.response_id = ? AND e.request_id = ?
            """, (response_id, request_id)).fetchone()
        if not row:
            row = self.db.execute("""
                SELECT request_id, correlation_key
                FROM evidence_requests
                WHERE request_id = ? AND status = 'sent'
            """, (request_id,)).fetchone()
        if not row:
            raise ValueError(f"No sent producer evidence request is waiting for reference {request_id}.")
        return publish_reply(
            self.db,
            self.client,
            row["request_id"],
            row["correlation_key"],
            values.get("producerEvidence"),
            response_id or None,
        )


def main():
    from run_a_worker import open_database

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report_id")
    parser.add_argument("--response-id", help="Reuse the same ID when retrying publication")
    parser.add_argument("--request-id", help="Choose the original request if the report has more than one")
    parser.add_argument("--url", default=os.environ.get("CAMUNDA_REST_ADDRESS", DEFAULT_URL))
    args = parser.parse_args()
    if not os.environ.get("BRFN_DB_PATH"):
        parser.error("Set BRFN_DB_PATH to the initialized SQLite file")

    with closing(open_database(Path(os.environ["BRFN_DB_PATH"]).resolve())) as db:
        try:
            request = select_request(db, args.report_id, args.request_id, args.response_id)
        except ValueError as error:
            parser.error(str(error))
        evidence_ref = args.response_id or f"EVIDENCE-DEMO-{request['request_id']}"
        store_reply(db, request["request_id"], evidence_ref, DEFAULT_REPLY_DETAILS)

    print(f"Saved producer response {evidence_ref}", flush=True)
    result = Camunda(args.url).request("POST", "/messages/publication", {
        "name": "BRFN.ProducerEvidence",
        "correlationKey": request["correlation_key"],
        "messageId": evidence_ref,
        "timeToLive": 30000,
        "variables": {
            "responseId": evidence_ref,
            "producerEvidence": DEFAULT_REPLY_DETAILS,
        },
    })
    print(f"Published {evidence_ref} as Camunda message {result['messageKey']}")


if __name__ == "__main__":
    main()
