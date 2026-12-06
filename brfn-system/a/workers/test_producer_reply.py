"""Unit tests for the standalone BRFN_ProducerReply Tasklist process and worker handlers."""

import json
import sqlite3
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import Mock

from functionality_a import AWorker
from publish_demo_reply import DEFAULT_REPLY_DETAILS, ProducerReplyWorker
from run_a_worker import complete_producer_reply_job


ROOT = Path(__file__).resolve().parents[3]
DATABASE = ROOT / "brfn-system/database"
A_FORMS = ROOT / "brfn-system/a/forms"
PRODUCER_REPLY_BPMN = ROOT / "models/producer-reply.bpmn"
PRODUCER_REPLY_FORM = A_FORMS / "BRFN_ProducerReply.form"


class ProducerReplyTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:", isolation_level=None)
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        for path in (
            DATABASE / "schema.sql",
            DATABASE / "seed.sql",
            DATABASE / "migrations/002-notification-journal.sql",
            DATABASE / "a-schema.sql",
            DATABASE / "a-seed.sql",
        ):
            self.db.executescript(path.read_text(encoding="utf-8"))
        self.a_worker = AWorker(self.db)
        self.client = Mock()
        self.client.request.return_value = {"messageKey": "9001"}
        self.helper = ProducerReplyWorker(self.db, self.client)

    def _create_waiting_request(self, report_id="REP-PR-01", process_key="5001", questions="Check seal batch 4."):
        opened = self.a_worker.handle("brfn-incident-open", {
            "reportId": report_id,
            "reporterRole": "administrator",
            "concern": "Seal defect",
            "productReference": "PROD-01",
            "supportingEvidence": "Photo attached",
        }, f"job-open-{process_key}", process_key)
        incident_id = opened["incidentId"]
        rev = opened["incidentRevision"]
        saved = self.a_worker.handle("brfn-evidence-request-save", {
            "incidentId": incident_id,
            "incidentRevision": rev,
            "productId": "PROD-01",
            "producerId": "SUP-01",
            "requestedQuestions": questions,
        }, f"job-req-{process_key}", process_key)
        self.a_worker.handle("brfn-producer-request-send", {
            "incidentId": incident_id,
            "incidentRevision": saved["incidentRevision"],
            "requestId": saved["requestId"],
        }, f"job-send-{process_key}", process_key)
        correlation_key = self.db.execute(
            "SELECT correlation_key FROM evidence_requests WHERE request_id = ?",
            (saved["requestId"],),
        ).fetchone()["correlation_key"]
        return incident_id, saved["requestId"], correlation_key

    def test_load_returns_not_found_when_no_requests_waiting(self):
        result = self.helper.handle("brfn-producer-reply-load", {})
        self.assertFalse(result["pendingFound"])
        self.assertEqual(result["pendingCount"], 0)
        self.assertIsNone(result["requestId"])

    def test_load_prefills_single_waiting_request(self):
        incident_id, request_id, _ = self._create_waiting_request()
        result = self.helper.handle("brfn-producer-reply-load", {})
        self.assertTrue(result["pendingFound"])
        self.assertEqual(result["pendingCount"], 1)
        self.assertEqual(result["incidentId"], incident_id)
        self.assertEqual(result["reportId"], "REP-PR-01")
        self.assertEqual(result["requestId"], request_id)
        self.assertEqual(result["producerId"], "SUP-01")
        self.assertEqual(result["requestedQuestions"], "Check seal batch 4.")
        self.assertEqual(result["producerEvidence"], DEFAULT_REPLY_DETAILS)

    def test_load_lists_all_waiting_requests_and_prefills_latest(self):
        _, first_req, _ = self._create_waiting_request("REP-PR-01", "5001", "First question")
        _, second_req, _ = self._create_waiting_request("REP-PR-02", "5002", "Second question")
        result = self.helper.handle("brfn-producer-reply-load", {})
        self.assertTrue(result["pendingFound"])
        self.assertEqual(result["pendingCount"], 2)
        self.assertEqual(result["requestId"], second_req)
        self.assertIn(first_req, result["pendingRequestList"])
        self.assertIn(second_req, result["pendingRequestList"])

    def test_publish_stores_inbox_row_and_publishes_zeebe_message(self):
        _, request_id, correlation_key = self._create_waiting_request()
        result = self.helper.handle("brfn-producer-reply-publish", {
            "requestId": request_id,
            "producerEvidence": "Batch 4 seal failed pressure test.",
            "responseId": "",
        })
        expected_ref = f"EVIDENCE-DEMO-{request_id}"
        self.assertEqual(result, {
            "publishedRequestId": request_id,
            "publishedResponseId": expected_ref,
            "publishedMessageKey": "9001",
        })
        row = self.db.execute(
            "SELECT request_id, details FROM producer_inbox WHERE response_id = ?",
            (expected_ref,),
        ).fetchone()
        self.assertEqual(tuple(row), (request_id, "Batch 4 seal failed pressure test."))
        self.client.request.assert_called_once_with("POST", "/messages/publication", {
            "name": "BRFN.ProducerEvidence",
            "correlationKey": correlation_key,
            "messageId": expected_ref,
            "timeToLive": 30000,
            "variables": {
                "responseId": expected_ref,
                "producerEvidence": "Batch 4 seal failed pressure test.",
            },
        })

    def test_publish_allows_idempotent_replay_and_rejects_mismatched_replay(self):
        _, request_id, _ = self._create_waiting_request()
        payload = {
            "requestId": request_id,
            "producerEvidence": "Confirmed seal defect.",
            "responseId": "RESP-FIXED-1",
        }
        first = self.helper.handle("brfn-producer-reply-publish", payload)
        second = self.helper.handle("brfn-producer-reply-publish", payload)
        self.assertEqual(first, second)
        with self.assertRaisesRegex(ValueError, "different reply"):
            self.helper.handle("brfn-producer-reply-publish", {
                **payload,
                "producerEvidence": "Changed text",
            })

    def test_publish_retries_idempotently_with_blank_response_id_after_request_answered(self):
        _, request_id, _ = self._create_waiting_request()
        payload = {
            "requestId": request_id,
            "producerEvidence": "Confirmed seal defect on retry.",
            "responseId": "",
        }
        first = self.helper.handle("brfn-producer-reply-publish", payload)
        # Simulate Operational A already consuming the message and marking the request answered.
        self.db.execute("UPDATE evidence_requests SET status = 'answered' WHERE request_id = ?", (request_id,))
        second = self.helper.handle("brfn-producer-reply-publish", payload)
        self.assertEqual(first, second)
        self.assertEqual(self.client.request.call_count, 2)

    def test_publish_rejects_unknown_request_or_blank_details(self):
        with self.assertRaisesRegex(ValueError, "No sent producer evidence request"):
            self.helper.handle("brfn-producer-reply-publish", {
                "requestId": "REQ-MISSING",
                "producerEvidence": "Confirmed defect.",
            })
        _, request_id, _ = self._create_waiting_request()
        with self.assertRaisesRegex(ValueError, "must not be blank"):
            self.helper.handle("brfn-producer-reply-publish", {
                "requestId": request_id,
                "producerEvidence": "   ",
            })

    def test_complete_producer_reply_job_handles_success_and_validation_failure(self):
        _, request_id, _ = self._create_waiting_request()
        job = {
            "type": "brfn-producer-reply-load",
            "jobKey": "77",
            "processInstanceKey": "88",
            "retries": 3,
            "variables": {},
        }
        complete_producer_reply_job(self.client, self.helper, job)
        method, path, body = self.client.request.call_args.args
        self.assertEqual((method, path), ("POST", "/jobs/77/completion"))
        self.assertTrue(body["variables"]["pendingFound"])
        self.assertEqual(body["variables"]["requestId"], request_id)

        self.client.request.reset_mock()
        bad_job = {
            "type": "brfn-producer-reply-publish",
            "jobKey": "78",
            "processInstanceKey": "88",
            "retries": 3,
            "variables": {"requestId": "REQ-MISSING", "producerEvidence": "Text"},
        }
        complete_producer_reply_job(self.client, self.helper, bad_job)
        method, path, body = self.client.request.call_args.args
        self.assertEqual((method, path), ("POST", "/jobs/78/failure"))
        self.assertEqual(body["retries"], 0)

    def test_producer_reply_bpmn_and_form_match_worker_contract(self):
        form = json.loads(PRODUCER_REPLY_FORM.read_text(encoding="utf-8"))
        self.assertEqual(form["id"], "BRFN_ProducerReply")
        keys = {c.get("key") for c in form["components"] if "key" in c}
        self.assertTrue({"requestId", "producerEvidence", "responseId", "incidentId", "reportId", "requestedQuestions"} <= keys)

        ns = {
            "bpmn": "http://www.omg.org/spec/BPMN/20100524/MODEL",
            "zeebe": "http://camunda.org/schema/zeebe/1.0",
        }
        root = ET.fromstring(PRODUCER_REPLY_BPMN.read_text(encoding="utf-8"))
        proc = root.find(".//bpmn:process[@id='BRFN_ProducerReply']", ns)
        self.assertIsNotNone(proc)
        self.assertEqual(proc.attrib.get("isExecutable"), "true")
        job_types = {el.attrib["type"] for el in proc.findall(".//zeebe:taskDefinition", ns)}
        self.assertEqual(job_types, {"brfn-producer-reply-load", "brfn-producer-reply-publish"})
        form_ids = {el.attrib["formId"] for el in proc.findall(".//zeebe:formDefinition", ns)}
        self.assertEqual(form_ids, {"BRFN_ProducerReply"})


if __name__ == "__main__":
    unittest.main()
