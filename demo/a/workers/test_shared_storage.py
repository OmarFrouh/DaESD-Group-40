"""Regression checks against the SQLite contract used by Functionality B."""

import json
import sqlite3
import unittest
from hashlib import sha256
from pathlib import Path

from functionality_a import AWorker, InvalidDecision, StaleRevision, encode

DATABASE = Path(__file__).resolve().parents[2] / "database"


class SharedStorageTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:", isolation_level=None)
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        for path in (
            DATABASE / "schema.sql", DATABASE / "seed.sql",
            DATABASE / "migrations/002-notification-journal.sql",
            DATABASE / "a-schema.sql", DATABASE / "a-seed.sql",
        ):
            self.db.executescript(path.read_text(encoding="utf-8"))
        self.worker = AWorker(self.db)
        self.report = {"reportId": "REPORT-SHARED", "reporterRole": "administrator",
                       "concern": "Fictional batch issue", "productReference": "PROD-01",
                       "supportingEvidence": "Fictional inspection evidence"}

    def job(self, kind, values, key, process="a"):
        return self.worker.handle(kind, values, key, process)

    def open_case(self):
        return self.report | self.job("brfn-incident-open", self.report, "intake")

    def ready_for_b(self):
        case = self.open_case()
        for name in ("product", "producer", "order"):
            case.update(self.job(f"brfn-{name}-lookup", case, name))
        case.update(riskFinding="confirmed", customerImpactPossible=True, findings="Batch confirmed")
        case.update(self.job("brfn-listing-suspend", case | {
            "suspensionApproved": True, "approvedProductId": "PROD-01", "approvedBy": "demo",
            "restrictionReason": "Fictional batch confirmed",
        }, "suspend"))
        return case | self.job("brfn-incident-save-assessment", case, "assessment")

    def test_a_writes_a_complete_b_handover_in_v2(self):
        case = self.ready_for_b()
        row = self.db.execute("SELECT * FROM incidents").fetchone()
        self.assertEqual(row["state"], "open")
        self.assertEqual(row["revision"], case["incidentRevision"])
        self.assertEqual(json.loads(row["handover_json"]), case["handover"])
        records = self.db.execute("SELECT kind, data_json FROM case_records ORDER BY revision, kind")
        self.assertEqual([r["kind"] for r in records], ["report", "containment", "investigation", "lookup"])
        self.assertEqual(self.db.execute("PRAGMA user_version").fetchone()[0], 2)
        self.assertEqual(self.db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_a_rejects_reused_job_key_with_other_input_or_owner(self):
        self.open_case()
        for payload, process in ((self.report | {"concern": "other"}, "a"), (self.report, "b")):
            with self.assertRaises(InvalidDecision):
                self.job("brfn-incident-open", payload, "intake", process)

    def test_stale_a_cannot_change_listing_or_case(self):
        case = self.ready_for_b()
        with self.assertRaises(StaleRevision):
            self.job("brfn-incident-save-assessment", case | {"incidentRevision": 1}, "stale")
        self.assertEqual(self.db.execute("SELECT max(revision) FROM case_changes").fetchone()[0],
                         case["incidentRevision"])

    def b_return(self, case, action, *, outstanding=None, actor="demo", zero=False):
        incident_id = case["incidentId"]
        expected = case["incidentRevision"]
        revision = expected + 1
        snapshot = case["handover"].copy()
        snapshot["outstandingActions"] = [] if outstanding is None else outstanding
        review = {
            "incidentId": incident_id, "decision": action, "reason": "Fictional authorised review",
            "reviewedRevision": expected, "savedRevision": revision, "reviewerId": actor,
            "reviewerAuthorised": True, "requiredActionsComplete": action == "closed",
            "operatorCompletion": {"actorId": actor, "incidentId": incident_id,
                                  "incidentRevision": expected, "elementId": "AuthorisedReview",
                                  "auditLogKey": "1-2", "processInstanceKey": "3",
                                  "elementInstanceKey": "4", "userTaskKey": "5"},
        }
        self.db.execute("BEGIN")
        with self.db:
            self.db.execute("INSERT INTO case_changes VALUES (?, ?, ?, 'B', 'saveAuthorisedReview', '{}', '2026-11-14T00:00:00Z')",
                            (incident_id, revision, f"B-OP-{revision}"))
            self.db.execute("UPDATE incidents SET revision = ?, handover_json = ? WHERE incident_id = ?",
                            (revision, json.dumps(snapshot), incident_id))
            self.db.execute("INSERT INTO case_records VALUES ('B-REVIEW', ?, ?, 'B', 'reviewDecision', ?)",
                            (incident_id, revision, json.dumps(review)))
            if action != "closed":
                work = {"incidentId": incident_id, "action": action, "savedRevision": revision,
                        "sourceReviewId": "B-REVIEW", "reviewerAuthorised": True,
                        "investigationActions": ["Check batch again"],
                        "communicationActions": ["Send updated advice"] if action == "both" else [],
                        "executionOrder": ["investigation", "communication"] if action == "both" else ["investigation"]}
                self.db.execute("INSERT INTO case_records VALUES ('B-WORK', ?, ?, 'B', 'furtherWork', ?)",
                                (incident_id, revision, json.dumps(work)))
                self.db.executemany("INSERT INTO case_record_links VALUES (?, ?, ?, ?)", [
                    (incident_id, "B-WORK", "B-REVIEW", "authorisedBy"),
                    (incident_id, "B-REVIEW", "B-WORK", "requestsWork"),
                ])
            if zero:
                lookup = self.db.execute("SELECT record_id FROM case_records WHERE kind = 'lookup'").fetchone()[0]
                self.db.execute("INSERT INTO case_records VALUES ('B-ZERO', ?, ?, 'B', 'notificationResults', ?)",
                                (incident_id, revision, json.dumps({"assessmentType": "zeroRecipients",
                                                                   "recipientCount": 0})))
                self.db.execute("INSERT INTO case_record_links VALUES (?, 'B-ZERO', ?, 'basedOnLookup')",
                                (incident_id, lookup))
        return case | {"returnedRevision": revision, "bResult": {
            "action": action, "incidentId": incident_id,
            **({"authorisedReviewId": "B-REVIEW"} if action == "closed" else {"furtherWorkRef": "B-WORK"}),
        }}

    def test_both_waits_for_exact_link_and_keeps_same_incident(self):
        case = self.ready_for_b()
        returned = self.b_return(case, "both", outstanding=["customerCommunication", "authorisedReview", "investigation"])
        verified = self.job("brfn-incident-verify-b-outcome", returned, "verify")
        self.assertEqual(verified["bOutcome"], "both")
        loaded = self.job("brfn-incident-load-return", returned | verified, "load")
        self.assertEqual(loaded["requestedInvestigation"], "Check batch again")
        partial = self.job("brfn-incident-save-assessment", loaded | {"findings": "Batch check underway"}, "partial")
        self.assertTrue(partial["investigationPending"])
        self.assertIn("investigation", partial["handover"]["outstandingActions"])
        completed = self.job("brfn-incident-save-assessment", loaded | partial | {
            "findings": "Rechecked the batch", "investigationCompleted": True,
        }, "completed")
        self.assertFalse(completed["investigationPending"])
        self.assertNotIn("investigation", completed["handover"]["outstandingActions"])
        self.assertEqual(tuple(self.db.execute("""
            SELECT r.incident_id, l.target_record_id FROM case_record_links l
            JOIN case_records r ON r.record_id = l.source_record_id WHERE l.relation = 'fulfilsWork'
        """).fetchone()), (case["incidentId"], "B-WORK"))

    def test_a_verifies_authorised_zero_closure_and_rejects_stale_or_cross_case(self):
        self.db.execute("DELETE FROM order_items WHERE product_id = 'PROD-01'")
        case = self.ready_for_b()
        returned = self.b_return(case, "closed", zero=True)
        for i, bad in enumerate((
            returned | {"returnedRevision": returned["returnedRevision"] - 1},
            returned | {"bResult": returned["bResult"] | {"incidentId": "OTHER"}},
            returned | {"bResult": returned["bResult"] | {"authorisedReviewId": "MISSING"}},
        )):
            self.assertEqual(self.job("brfn-incident-verify-b-outcome", bad, f"bad-{i}")["bOutcome"], "invalid")
        self.assertEqual(self.db.execute("SELECT state FROM incidents").fetchone()[0], "open")
        result = self.job("brfn-incident-verify-b-outcome", returned, "good")
        self.assertTrue(result["closureVerified"])
        self.assertEqual(self.db.execute("SELECT state FROM incidents").fetchone()[0], "closed")
        self.assertEqual(self.job("brfn-incident-verify-b-outcome", returned, "good"), result)

    def test_reporter_hears_the_outcome_after_b_closure(self):
        self.db.execute("DELETE FROM order_items WHERE product_id = 'PROD-01'")
        case = self.ready_for_b()
        returned = self.b_return(case, "closed", zero=True)
        with self.assertRaises(InvalidDecision):
            self.job("brfn-reporter-outcome-send", returned, "before-closure")
        self.job("brfn-incident-verify-b-outcome", returned, "verify")
        with self.assertRaises(InvalidDecision):
            self.job("brfn-reporter-outcome-send", returned, "other-owner", process="b")
        sent = self.job("brfn-reporter-outcome-send", returned, "reply")
        self.assertEqual(sent["reporterOutcome"], "closedAfterCustomerCommunication")
        row = self.db.execute("SELECT * FROM a_outbound_messages WHERE purpose = 'reporterOutcome'").fetchone()
        body = json.loads(row["body_json"])
        self.assertEqual((row["recipient_role"], row["recipient_ref"]), ("administrator", "REPORT-SHARED"))
        self.assertEqual((body["riskFinding"], body["saleStatus"]), ("confirmed", "suspended"))
        self.assertNotIn("orderLinks", body)
        # Sending the reply does not change the closed incident that B and A agreed on.
        self.assertEqual(self.db.execute("SELECT state, revision FROM incidents").fetchone()[:],
                         ("closed", body["closedRevision"]))

    def test_suspension_sends_one_notice_to_the_producer(self):
        case = self.ready_for_b()
        notices = self.db.execute(
            "SELECT * FROM a_outbound_messages WHERE purpose = 'producerSuspensionNotice'").fetchall()
        self.assertEqual(len(notices), 1)
        body = json.loads(notices[0]["body_json"])
        self.assertEqual((notices[0]["recipient_ref"], body["productId"], body["contactAddress"]),
                         ("SUP-01", "PROD-01", "producer-sup-01@brfn.example"))
        self.assertEqual(body["restrictionRef"], case["restrictionEvidence"])
        self.assertEqual(notices[0]["message_id"], case["producerNoticeRef"])

    def test_a_rejects_closure_with_outstanding_work(self):
        case = self.ready_for_b()
        returned = self.b_return(case, "closed", outstanding=["customerCommunication"])
        self.assertFalse(self.job("brfn-incident-verify-b-outcome", returned, "blocked")["closureVerified"])

    def test_a_rejects_an_unauthorised_b_reviewer(self):
        self.db.execute("DELETE FROM order_items WHERE product_id = 'PROD-01'")
        case = self.ready_for_b()
        returned = self.b_return(case, "closed", actor="viewer", zero=True)
        self.assertFalse(self.job("brfn-incident-verify-b-outcome", returned, "blocked")["closureVerified"])

    def test_producer_evidence_used_in_handover_and_linked(self):
        case = self.open_case()
        for name in ("product", "producer", "order"):
            case.update(self.job(f"brfn-{name}-lookup", case, name))
        case.update(self.job("brfn-evidence-request-save", case | {"requestedQuestions": "Batch reference?"}, "request"))
        case.update(self.job("brfn-producer-request-send", case, "send"))
        case.update(self.job("brfn-evidence-response-save", case | {
            "responseId": "REPLY-1", "producerEvidence": "Batch 18 was affected.",
        }, "reply"))
        saved = self.job("brfn-incident-save-assessment", case | {
            "riskFinding": "confirmed", "findings": "Batch 18 was affected.",
        }, "assessment")
        self.assertEqual(saved["handover"]["evidenceReferences"], ["REPLY-1"])
        link = self.db.execute("""
            SELECT target_record_id FROM case_record_links WHERE relation = 'basedOnEvidence'
        """).fetchone()
        self.assertEqual(link["target_record_id"], "REPLY-1")

    def test_transaction_failure_rolls_back_listing_revision_and_receipt(self):
        case = self.open_case()
        self.db.execute("""
            CREATE TRIGGER reject_case_record BEFORE INSERT ON case_records
            WHEN NEW.kind = 'containment'
            BEGIN SELECT RAISE(ABORT, 'fixture stops containment save'); END
        """)
        suspension = case | {"riskFinding": "confirmed", "productId": "PROD-01", "approvedBy": "demo",
                             "approvedProductId": "PROD-01", "suspensionApproved": True, "restrictionReason": "Confirmed"}
        with self.assertRaises(sqlite3.IntegrityError):
            self.job("brfn-listing-suspend", suspension, "suspend")
        self.assertEqual(self.db.execute("SELECT revision FROM incidents").fetchone()[0], 1)
        self.assertEqual(self.db.execute("SELECT sale_status FROM products WHERE product_id = 'PROD-01'").fetchone()[0],
                         "available")
        self.assertIsNone(self.db.execute("SELECT 1 FROM worker_receipts WHERE job_key = 'suspend'").fetchone())

    def test_authenticated_task_actor_cannot_be_replaced_by_assignee(self):
        from unittest.mock import Mock
        from run_a_worker import Camunda

        task = {"processInstanceKey": "33", "elementInstanceKey": "22", "userTaskKey": "11", "assignee": "demo"}
        audit = {k: task[k] for k in ("processInstanceKey", "elementInstanceKey", "userTaskKey")} | {
            "entityType": "USER_TASK", "operationType": "COMPLETE", "category": "USER_TASKS",
            "result": "SUCCESS", "actorType": "USER", "actorId": "viewer",
        }
        client = Camunda("http://127.0.0.1:18080/v2")
        client.request = Mock(return_value={"items": [audit], "page": {"hasMoreTotalItems": False}})
        self.assertEqual(client.completion_actor(task), "viewer")
        client.request.return_value["items"] = [audit, audit]
        self.assertIsNone(client.completion_actor(task))

    def test_a_requires_follow_up_for_a_failed_latest_notification(self):
        case = self.ready_for_b()
        incident_id = case["incidentId"]
        closure = self.b_return(case, "closed")
        snapshot = case["handover"]
        concern = {key: snapshot[key] for key in (
            "productId", "riskFinding", "findings", "evidenceReferences", "uncertainties",
        )}
        concern_key = "CONCERN-" + sha256(encode(concern).encode()).hexdigest()
        # Probe the coverage rule independently of review and revision validation.
        # B's returned review must pass those checks separately.
        fake_change = closure["returnedRevision"]
        self.db.execute("INSERT INTO case_records VALUES ('RESULTS', ?, ?, 'B', 'notificationResults', '{}')",
                        (incident_id, fake_change))
        state = snapshot | {"notificationResultsRef": "RESULTS"}
        for status, customer, orders in (
            ("accepted", "CUS-01", ["ORD-01", "ORD-02"]),
            ("failed", "CUS-02", ["ORD-03"]),
        ):
            attempt = {"customerId": customer, "orderIds": orders, "status": status, "concernKey": concern_key}
            self.db.execute("INSERT INTO case_records VALUES (?, ?, ?, 'B', 'notificationAttempt', ?)",
                            (customer, incident_id, fake_change, json.dumps(attempt)))
        self.assertFalse(self.worker.communication_recorded({"incident_id": incident_id}, state))
        evidence = {"evidenceType": "customerContact", "customerId": "CUS-02",
                    "orderIds": ["ORD-03"], "concernKey": concern_key}
        follow_up = {"followUpOutcome": "contactEvidenced", "followUpAction": "manualContact",
                     "followUpEvidenceRef": "PROOF", "customerId": "CUS-02"}
        for ref, data in (("PROOF", evidence), ("FOLLOW-UP", follow_up)):
            self.db.execute("INSERT INTO case_records VALUES (?, ?, ?, 'B', 'followUp', ?)",
                            (ref, incident_id, fake_change, json.dumps(data)))
        for target, relation in (("CUS-02", "priorAttempt"), ("PROOF", "contactEvidence")):
            self.db.execute("INSERT INTO case_record_links VALUES (?, 'FOLLOW-UP', ?, ?)",
                            (incident_id, target, relation))
        self.assertTrue(self.worker.communication_recorded({"incident_id": incident_id}, state))

    def test_changed_findings_retain_only_earlier_notices_in_authorised_scope(self):
        for variant in ("retained", "unreviewed", "wrong-order", "unlinked", "unlinked-evidence",
                        "targeted", "superseded"):
            with self.subTest(variant=variant):
                self.check_retained_notice(variant)

    def check_retained_notice(self, variant):
        self.setUp()
        case = self.ready_for_b()
        incident_id = case["incidentId"]
        snapshot = case["handover"] | {"findings": "Revised batch findings", "notificationResultsRef": "RESULTS"}
        concern = {key: snapshot[key] for key in (
            "productId", "riskFinding", "findings", "evidenceReferences", "uncertainties",
        )}
        concern_key = "CONCERN-" + sha256(encode(concern).encode()).hexdigest()
        revision = case["incidentRevision"]

        def save_b_records(*records):
            nonlocal revision
            revision += 1
            with self.db:
                self.db.execute("BEGIN")
                self.db.execute(
                    "INSERT INTO case_changes VALUES (?, ?, ?, 'B', 'testBChange', '{}', '2026-11-15T00:00:00Z')",
                    (incident_id, revision, f"B-{revision}"),
                )
                self.db.execute("UPDATE incidents SET revision = ? WHERE incident_id = ?", (revision, incident_id))
                self.db.executemany("INSERT INTO case_records VALUES (?, ?, ?, 'B', ?, ?)", [
                    (ref, incident_id, revision, kind, json.dumps(data)) for ref, kind, data in records
                ])

        save_b_records(("ORIGINAL", "notificationAttempt", {
            "customerId": "CUS-01", "orderIds": ["ORD-01"] if variant == "wrong-order" else ["ORD-01", "ORD-02"],
            "status": "accepted", "concernKey": "old-findings",
        }))
        review = {
            "incidentId": incident_id, "decision": "both", "reason": "Recheck and notify selected customers",
            "reviewedRevision": revision, "savedRevision": revision + 1,
            "reviewerId": "demo", "reviewerAuthorised": True,
            "reviewedEvidenceReferences": [] if variant == "unreviewed" else ["ORIGINAL"],
            "operatorCompletion": {"actorId": "demo", "incidentId": incident_id,
                                   "incidentRevision": revision, "elementId": "AuthorisedReview",
                                   "auditLogKey": "1-2", "processInstanceKey": "3",
                                   "elementInstanceKey": "4", "userTaskKey": "5"},
        }
        save_b_records(("SCOPE", "reviewDecision", review), ("WORK", "furtherWork", {
            "incidentId": incident_id, "action": "both", "sourceReviewId": "SCOPE",
            "savedRevision": revision + 1, "reviewerAuthorised": True,
            "communicationTargetIds": ["CUS-01", "CUS-02"] if variant == "targeted" else ["CUS-02"],
        }))
        if variant != "unlinked":
            self.db.executemany("INSERT INTO case_record_links VALUES (?, ?, ?, ?)", [
                (incident_id, "WORK", "SCOPE", "authorisedBy"),
                (incident_id, "SCOPE", "WORK", "requestsWork"),
            ])
        if variant != "unlinked-evidence":
            self.db.execute(
                "INSERT INTO case_record_links VALUES (?, 'SCOPE', 'ORIGINAL', 'reviewEvidence')", (incident_id,),
            )
        if variant == "superseded":
            save_b_records(("LATER", "furtherWork", {"action": "investigate", "carriedForwardWorkRefs": ["WORK"]}))
            self.db.execute("INSERT INTO case_record_links VALUES (?, 'LATER', 'WORK', 'supersedesWork')", (incident_id,))
        save_b_records(("REPEAT", "notificationAttempt", {
            "customerId": "CUS-02", "orderIds": ["ORD-03"], "status": "accepted", "concernKey": concern_key,
        }), ("RESULTS", "notificationResults", {"stage": "sendComplete", "workRequestRef": "WORK"}))
        self.assertEqual(self.worker.communication_recorded({"incident_id": incident_id}, snapshot),
                         variant == "retained")

    def test_a_initialiser_leaves_old_database_untouched(self):
        import tempfile
        from init_a_storage import initialise

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "previous.sqlite"
            sqlite3.connect(path).close()
            before = path.read_bytes()
            with self.assertRaisesRegex(ValueError, "BRFN SQLite v2"):
                initialise(path)
            self.assertEqual(path.read_bytes(), before)
