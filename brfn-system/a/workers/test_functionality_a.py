import json
import sqlite3
import unittest
from pathlib import Path

DATABASE = Path(__file__).resolve().parents[2] / "database"


class FunctionalityATest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:", isolation_level=None)
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        for path in (DATABASE / "schema.sql", DATABASE / "seed.sql", DATABASE / "migrations/002-notification-journal.sql",
                     DATABASE / "a-schema.sql", DATABASE / "a-seed.sql"):
            self.assertTrue(path.is_file(), f"Missing {path}")
            self.db.executescript(path.read_text(encoding="utf-8"))

    def test_request_recovery_can_supply_missing_questions(self):
        from functionality_a import AWorker, InvalidDecision

        worker = AWorker(self.db)
        opened = worker.handle("brfn-incident-open", {
            "reportId": "REPORT-01", "reporterRole": "administrator",
            "concern": "Fictional issue", "productReference": "PROD-01",
        }, "open", "case")
        request = opened | {"productId": "PROD-01", "producerId": "SUP-01", "requestedQuestions": " "}
        with self.assertRaisesRegex(InvalidDecision, "requestedQuestions"):
            worker.handle("brfn-evidence-request-save", request, "invalid", "case")
        result = worker.handle("brfn-evidence-request-save", request | {
            "correctedRequestedQuestions": "Which batch was affected?",
        }, "corrected", "case")
        saved = self.db.execute("SELECT questions FROM evidence_requests WHERE request_id = ?",
                                (result["requestId"],)).fetchone()
        self.assertEqual(saved["questions"], "Which batch was affected?")

    def test_reply_prefers_pending_request_and_allows_explicit_replay(self):
        from functionality_a import AWorker
        from publish_demo_reply import select_request, store_reply

        AWorker(self.db).handle("brfn-incident-open", {
            "reportId": "REPORT-01", "reporterRole": "administrator",
            "concern": "Fictional issue", "productReference": "PROD-01",
        }, "open", "case")
        incident = self.db.execute("SELECT incident_id FROM incidents").fetchone()[0]
        sql = """INSERT INTO evidence_requests
                 (request_id, incident_id, producer_id, correlation_key, questions, status)
                 VALUES (?, ?, 'SUP-01', ?, 'Which batch?', ?)"""
        self.db.execute(sql, ("OLD", incident, "previous", "answered"))
        self.db.execute(sql, ("NEW", incident, "next", "sent"))
        store_reply(self.db, "OLD", "REPLY-OLD", "Fictional reply")
        self.assertEqual(select_request(self.db, "REPORT-01")["request_id"], "NEW")
        self.assertEqual(select_request(self.db, "REPORT-01", response_id="REPLY-OLD")["request_id"], "OLD")
        self.db.execute(sql, ("OTHER", incident, "other", "sent"))
        with self.assertRaisesRegex(ValueError, "NEW, OTHER"):
            select_request(self.db, "REPORT-01")
        self.assertEqual(select_request(self.db, "REPORT-01", "OTHER")["request_id"], "OTHER")

    def test_seed_traces_three_orders_and_two_distinct_customers(self):
        rows = self.db.execute("""
            SELECT o.order_id, o.customer_id FROM order_items i
            JOIN orders o ON o.order_id = i.order_id
            WHERE i.product_id = 'PROD-01' ORDER BY o.order_id
        """).fetchall()
        self.assertEqual([tuple(row) for row in rows], [
            ("ORD-01", "CUS-01"), ("ORD-02", "CUS-01"), ("ORD-03", "CUS-02"),
        ])
        self.assertEqual(self.db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_report_retry_and_stale_revision_cannot_duplicate_history(self):
        self.assertTrue(Path(__file__).with_name("functionality_a.py").is_file(), "Missing A worker")
        from functionality_a import AWorker, StaleRevision

        worker = AWorker(self.db)
        report = {
            "reportId": "REPORT-01", "reporterRole": "administrator",
            "concern": "Fictional quality concern", "productReference": "PROD-01",
        }
        first = worker.handle("brfn-incident-open", report, "1", "instance-1")
        self.assertEqual(first["incidentRevision"], 1)
        self.assertEqual(worker.handle("brfn-incident-open", report, "1", "instance-1"), first)
        values = first | {"uncertainties": ["Producer reply pending"]}
        saved = worker.handle("brfn-evidence-gaps-save", values, "2", "instance-1")
        self.assertEqual(saved["incidentRevision"], 2)
        self.assertEqual(worker.handle("brfn-evidence-gaps-save", values, "2", "instance-1"), saved)
        with self.assertRaises(StaleRevision):
            worker.handle("brfn-evidence-gaps-save", values, "3", "instance-1")
        self.assertEqual(self.db.execute("SELECT count(*) FROM reports").fetchone()[0], 1)
        self.assertEqual(self.db.execute("SELECT count(*) FROM case_changes").fetchone()[0], 2)

    def test_replay_accepts_json_key_order_from_existing_receipts(self):
        from functionality_a import AWorker


        values = {"reportId": "REPORT-REPLAY", "reporterRole": "administrator",
                  "concern": "Seal issue", "productReference": "PROD-01"}
        worker = AWorker(self.db)
        first = worker.handle("brfn-incident-open", values, "job-replay", "process-replay")
        self.db.execute("UPDATE worker_receipts SET input_json = ? WHERE job_key = ?",
                        (json.dumps(values), "job-replay"))
        replay = worker.handle("brfn-incident-open", values, "job-replay", "process-replay")
        self.assertEqual(first, replay)
        self.assertEqual(1, self.db.execute("SELECT count(*) FROM incidents").fetchone()[0])

    def test_approval_requires_an_authorised_user_and_the_matching_listing(self):
        self.assertTrue(Path(__file__).with_name("functionality_a.py").is_file(), "Missing A worker")
        from functionality_a import AWorker, InvalidDecision

        worker = AWorker(self.db)
        intake = worker.handle("brfn-incident-open", {
            "reportId": "REPORT-02", "reporterRole": "administrator",
            "concern": "Fictional concern",
        }, "4", "instance-2")
        values = intake | {
            "riskFinding": "confirmed", "suspensionApproved": True,
            "productId": "PROD-01", "approvedProductId": "PROD-01",
            "restrictionReason": "Evidence supports suspension",
        }
        for approval in (
            {"approvedBy": "customer"},
            {"approvedBy": "demo", "approvedProductId": "PROD-OTHER"},
        ):
            with self.assertRaises(InvalidDecision):
                worker.handle("brfn-listing-suspend", values | approval, "5", "instance-2")
        self.assertEqual(self.db.execute(
            "SELECT sale_status FROM products WHERE product_id = 'PROD-01'"
        ).fetchone()[0], "available")

    def test_confirmed_case_saves_a_typed_handover_without_unrelated_orders(self):
        self.assertTrue(Path(__file__).with_name("functionality_a.py").is_file(), "Missing A worker")
        from functionality_a import AWorker

        worker = AWorker(self.db)
        report = {
            "reportId": "REPORT-03", "reporterRole": "administrator",
            "concern": "Fictional concern", "productReference": "PROD-01",
        }
        case = report | worker.handle("brfn-incident-open", report, "10", "instance-3")
        for key, job in enumerate(("product", "producer", "order"), 11):
            case.update(worker.handle(f"brfn-{job}-lookup", case, str(key), "instance-3"))
        case.update({
            "riskFinding": "confirmed", "customerImpactPossible": True,
            "findings": "Batch issue confirmed", "evidenceReferences": [],
            "suspensionApproved": True, "approvedProductId": "PROD-01",
            "approvedBy": "demo", "restrictionReason": "Batch issue confirmed",
        })
        case.update(worker.handle("brfn-listing-suspend", case, "14", "instance-3"))
        saved = worker.handle("brfn-incident-save-assessment", case, "15", "instance-3")
        self.assertEqual(saved["incidentRevision"], 3)
        self.assertEqual(saved["handoverMode"], "communicationAndReview")
        self.assertEqual(saved["handover"]["saleStatus"], "suspended")
        self.assertEqual(saved["handover"]["orderLinks"], [
            {"orderId": f"ORD-0{number}", "fulfilmentStatus": "fulfilled"}
            for number in range(1, 4)
        ])
        self.assertEqual(saved["handover"]["outstandingActions"], [
            "customerCommunication", "authorisedReview",
        ])


    def ready_for_b(self, policy="pending", risk="confirmed", product="PROD-EMPTY"):
        from functionality_a import AWorker

        worker = AWorker(self.db, early_closure_policy=policy)
        self.db.execute("INSERT INTO products VALUES ('PROD-EMPTY','SUP-01','No orders','available')")
        report = {"reportId": "R-A", "reporterRole": "administrator", "concern": "Batch check",
                  "productReference": product, "supportingEvidence": "Batch inspection record"}
        case = report | worker.handle("brfn-incident-open", report, "21", "a")
        for key, stage in enumerate(("product", "producer", "order"), 22):
            case.update(worker.handle(f"brfn-{stage}-lookup", case, str(key), "a"))
        case.update({"riskFinding": risk, "findings": "Inspection completed", "evidenceReferences": []})
        case.update(worker.handle("brfn-incident-save-assessment", case, "25", "a"))
        return worker, case

    def test_producer_reply_keeps_original_content_when_replayed(self):
        from functionality_a import AWorker
        from publish_demo_reply import store_reply

        worker = AWorker(self.db)
        report = {"reportId": "R-P", "reporterRole": "producer", "concern": "Batch concern"}
        case = worker.handle("brfn-incident-open", report, "60", "a")
        case.update({"productId": "PROD-01", "producerId": "SUP-01", "requestedQuestions": "Which batch?"})
        case.update(worker.handle("brfn-evidence-request-save", case, "61", "a"))
        case.update(worker.handle("brfn-producer-request-send", case, "62", "a"))
        store_reply(self.db, case["requestId"], "RESP-P", "Batch 12")
        store_reply(self.db, case["requestId"], "RESP-P", "Batch 12")
        with self.assertRaises(ValueError):
            store_reply(self.db, case["requestId"], "RESP-P", "Batch 13")
        case.update({"responseId": "RESP-P", "producerEvidence": "Batch 12"})
        worker.handle("brfn-evidence-response-save", case, "63", "a")
        self.assertEqual(self.db.execute("SELECT count(*) FROM case_records WHERE kind = 'evidence'").fetchone()[0], 1)
        inbox = self.db.execute("SELECT details, recorded_at FROM producer_inbox").fetchone()
        self.assertEqual(inbox["details"], "Batch 12")
        self.assertIsNotNone(inbox["recorded_at"])

    def test_early_review_requires_explicit_policy_and_saved_evidence(self):
        worker, case = self.ready_for_b("reviewInA", "noRisk")
        self.assertTrue(case["earlyClosureEligible"])
        decision = case | {"earlyReviewDecision": "close", "earlyReviewReason": "Evidence clears the concern", "reviewedBy": "demo"}
        verified = worker.handle("brfn-incident-early-review-save", decision, "52", "a")
        self.assertEqual(verified["earlyClosureStatus"], "closed")
        self.assertTrue(verified["earlyReviewId"])

    def test_reporter_hears_the_early_no_risk_outcome_once(self):
        from functionality_a import InvalidDecision

        worker, case = self.ready_for_b("reviewInA", "noRisk")
        with self.assertRaisesRegex(InvalidDecision, "after an authorised closure"):
            worker.handle("brfn-reporter-outcome-send", case, "too-early", "a")
        decision = case | {"earlyReviewDecision": "close", "earlyReviewReason": "Evidence clears the concern",
                           "reviewedBy": "demo"}
        case.update(worker.handle("brfn-incident-early-review-save", decision, "52", "a"))
        sent = worker.handle("brfn-reporter-outcome-send", case, "53", "a")
        self.assertEqual(sent["reporterOutcome"], "closedNoRiskInA")
        self.assertEqual(worker.handle("brfn-reporter-outcome-send", case, "53", "a"), sent)
        self.assertEqual(worker.handle("brfn-reporter-outcome-send", case, "54", "a")["reporterOutcomeRef"],
                         sent["reporterOutcomeRef"])
        message = self.db.execute("SELECT * FROM a_outbound_messages WHERE purpose = 'reporterOutcome'").fetchall()
        self.assertEqual(len(message), 1)
        body = json.loads(message[0]["body_json"])
        self.assertEqual((message[0]["recipient_ref"], body["riskFinding"], body["authorisedReviewId"]),
                         ("R-A", "noRisk", case["earlyReviewId"]))
        self.assertIn(case["incidentId"], body["followUp"])

    def test_reporter_gets_one_progress_update_while_the_case_is_open(self):
        from functionality_a import InvalidDecision

        worker, case = self.ready_for_b("reviewInA", "noRisk")
        before = self.db.execute("SELECT revision FROM incidents WHERE incident_id = ?", (case["incidentId"],)).fetchone()[0]
        sent = worker.handle("brfn-reporter-progress-send", case, "61", "a")
        self.assertEqual(worker.handle("brfn-reporter-progress-send", case, "62", "a"), sent)
        rows = self.db.execute("SELECT * FROM a_outbound_messages WHERE purpose = 'reporterProgressUpdate'").fetchall()
        self.assertEqual(len(rows), 1)
        body = json.loads(rows[0]["body_json"])
        self.assertEqual((rows[0]["recipient_ref"], body["incidentId"], body["status"]),
                         ("R-A", case["incidentId"], "investigating"))
        self.assertNotIn("orderLinks", body)
        after = self.db.execute("SELECT revision FROM incidents WHERE incident_id = ?", (case["incidentId"],)).fetchone()[0]
        self.assertEqual(after, before)
        with self.assertRaisesRegex(InvalidDecision, "incident this process owns"):
            worker.handle("brfn-reporter-progress-send", case, "63", "other-process")

    def test_progress_update_after_closure_is_skipped_without_failing(self):
        worker, case = self.ready_for_b("reviewInA", "noRisk")
        decision = case | {"earlyReviewDecision": "close", "earlyReviewReason": "Evidence clears the concern",
                           "reviewedBy": "demo"}
        case.update(worker.handle("brfn-incident-early-review-save", decision, "71", "a"))
        self.assertEqual(worker.handle("brfn-reporter-progress-send", case, "72", "a"), {"reporterProgressRef": None})
        self.assertEqual(self.db.execute(
            "SELECT COUNT(*) FROM a_outbound_messages WHERE purpose = 'reporterProgressUpdate'").fetchone()[0], 0)

    def test_older_rehearsal_database_accepts_progress_updates(self):
        import sqlite3
        from run_a_worker import upgrade_outbound_messages

        db = sqlite3.connect(":memory:", isolation_level=None)  # as run_a_worker.open_database
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("CREATE TABLE incidents (incident_id TEXT PRIMARY KEY NOT NULL) STRICT")
        db.execute("INSERT INTO incidents VALUES ('INC-1')")
        db.execute("""CREATE TABLE a_outbound_messages (message_id TEXT PRIMARY KEY NOT NULL,
            incident_id TEXT NOT NULL REFERENCES incidents(incident_id),
            purpose TEXT NOT NULL CHECK (purpose IN ('reporterOutcome', 'producerSuspensionNotice')),
            subject_ref TEXT NOT NULL, recipient_role TEXT NOT NULL, recipient_ref TEXT NOT NULL, channel TEXT NOT NULL,
            body_json TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE (purpose, subject_ref)) STRICT""")
        db.execute("INSERT INTO a_outbound_messages VALUES ('MSG-1', 'INC-1', 'reporterOutcome', 'R-1', 'customer', 'R-1', 'simulated', '{}', 't')")
        upgrade_outbound_messages(db)
        upgrade_outbound_messages(db)
        self.assertEqual(db.execute("SELECT message_id FROM a_outbound_messages").fetchall(), [("MSG-1",)])
        self.assertIn("reporterProgressUpdate",
                      db.execute("SELECT sql FROM sqlite_master WHERE name = 'a_outbound_messages'").fetchone()[0])
        self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
        self.assertFalse(db.in_transaction)
        db.execute("""INSERT INTO a_outbound_messages VALUES ('MSG-2', 'INC-1', 'reporterProgressUpdate', 'R-1',
            'customer', 'R-1', 'simulated', '{}', 't')""")
        with self.assertRaises(sqlite3.IntegrityError):
            db.execute("""INSERT INTO a_outbound_messages VALUES ('MSG-3', 'INC-404', 'reporterProgressUpdate', 'R-2',
                'customer', 'R-2', 'simulated', '{}', 't')""")

    def test_follow_up_report_links_the_earlier_incident(self):
        from functionality_a import AWorker

        worker = AWorker(self.db)
        first = worker.handle("brfn-incident-open", {
            "reportId": "R-FIRST", "reporterRole": "customer", "concern": "Mould in jar",
        }, "first", "case-1")
        self.assertEqual((first["relatedIncidentId"], first["relatedIncidentStatus"]), (None, "none"))
        follow_up = {"reportId": "R-AGAIN", "reporterRole": "customer", "concern": "Not satisfied with the outcome"}
        second = worker.handle("brfn-incident-open", follow_up | {"relatedIncidentId": f" {first['incidentId']} "},
                               "second", "case-2")
        self.assertNotEqual(second["incidentId"], first["incidentId"])
        self.assertEqual((second["relatedIncidentId"], second["relatedIncidentStatus"]), (first["incidentId"], "linked"))
        saved = self.db.execute("SELECT data_json FROM reports WHERE incident_id = ?", (second["incidentId"],)).fetchone()
        self.assertEqual(json.loads(saved["data_json"])["relatedIncidentId"], first["incidentId"])

    def test_mistyped_earlier_reference_still_records_the_report(self):
        from functionality_a import AWorker

        worker = AWorker(self.db)
        opened = worker.handle("brfn-incident-open", {
            "reportId": "R-TYPO", "reporterRole": "customer", "concern": "Allergen not declared",
            "relatedIncidentId": "INC-TYPO",
        }, "typo", "case-3")
        self.assertEqual((opened["relatedIncidentId"], opened["relatedIncidentStatus"]), (None, "notFound"))
        saved = json.loads(self.db.execute("SELECT data_json FROM reports WHERE incident_id = ?",
                                           (opened["incidentId"],)).fetchone()["data_json"])
        self.assertEqual(saved["unmatchedIncidentReference"], "INC-TYPO")
        self.assertNotIn("relatedIncidentId", saved)

    def test_default_early_closure_policy_enables_review_in_a(self):
        from functionality_a import AWorker

        worker = AWorker(self.db)
        self.assertEqual(worker.early_closure_policy, "reviewInA")
        self.db.execute("INSERT INTO products VALUES ('PROD-CLEAN','SUP-01','Cleared item','available')")
        report = {"reportId": "R-CLEAN", "reporterRole": "customer", "concern": "Check batch",
                  "productReference": "PROD-CLEAN", "supportingEvidence": "Lab inspection record"}
        case = report | worker.handle("brfn-incident-open", report, "70", "clean-a")
        for key, stage in enumerate(("product", "producer", "order"), 71):
            case.update(worker.handle(f"brfn-{stage}-lookup", case, str(key), "clean-a"))
        case.update(worker.handle("brfn-incident-save-assessment", case | {
            "riskFinding": "noRisk", "findings": "Lab inspection confirmed no risk", "evidenceReferences": [],
        }, "74", "clean-a"))
        self.assertTrue(case["earlyClosureEligible"])
        self.assertEqual(case["earlyNoRiskClosurePolicy"], "reviewInA")
        closed = worker.handle("brfn-incident-early-review-save", case | {
            "earlyReviewDecision": "close", "earlyReviewReason": "Cleared by lab record", "reviewedBy": "demo",
        }, "75", "clean-a")
        self.assertEqual(closed["earlyClosureStatus"], "closed")

    def test_evidence_gaps_record_producer_follow_up_owner_and_deadline(self):
        from functionality_a import AWorker

        worker = AWorker(self.db)
        opened = worker.handle("brfn-incident-open", {
            "reportId": "R-GAP", "reporterRole": "customer", "concern": "Allergen query",
            "productReference": "PROD-01",
        }, "80", "gap-a")
        saved = worker.handle("brfn-evidence-gaps-save", opened | {
            "evidenceGapReason": "Producer has not replied yet",
            "producerFollowUpOwner": "Omar (A investigator)",
            "producerFollowUpDeadline": "2026-12-08",
        }, "81", "gap-a")
        self.assertIn("contactProducer", saved["outstandingActions"])
        self.assertEqual(saved["producerFollowUpOwner"], "Omar (A investigator)")
        self.assertEqual(saved["producerFollowUpDeadline"], "2026-12-08")
        self.assertTrue(any("Omar (A investigator)" in item and "2026-12-08" in item for item in saved["uncertainties"]))
        change = json.loads(self.db.execute(
            "SELECT request_json FROM case_changes WHERE incident_id = ? AND change_kind = 'evidenceGapsSaved'",
            (opened["incidentId"],),
        ).fetchone()["request_json"])
        self.assertEqual(change["producerFollowUpOwner"], "Omar (A investigator)")
        self.assertEqual(change["producerFollowUpDeadline"], "2026-12-08")

    def test_confirmed_without_suspension_records_authorised_containment_decision(self):
        from functionality_a import AWorker

        worker = AWorker(self.db)
        report = {"reportId": "R-NOSUSP", "reporterRole": "administrator", "concern": "Single spoiled jar",
                  "productReference": "PROD-01", "supportingEvidence": "Isolated transport damage"}
        case = report | worker.handle("brfn-incident-open", report, "90", "nosusp-a")
        for key, stage in enumerate(("product", "producer", "order"), 91):
            case.update(worker.handle(f"brfn-{stage}-lookup", case, str(key), "nosusp-a"))
        # Unauthorised user or wrong listing does not write a notSuspended containment record.
        unauth = worker.handle("brfn-incident-save-assessment", case | {
            "riskFinding": "confirmed", "customerImpactPossible": True,
            "findings": "Single damaged jar", "evidenceReferences": [],
            "suspensionApproved": False, "approvedProductId": "PROD-01",
            "approvedBy": "customer", "restrictionReason": "Isolated jar only",
        }, "94", "nosusp-a")
        self.assertEqual(self.db.execute(
            "SELECT count(*) FROM case_records WHERE incident_id = ? AND kind = 'containment'",
            (case["incidentId"],),
        ).fetchone()[0], 0)
        # Authorised staff decision on exact listing records notSuspended with actual saleStatus.
        saved = worker.handle("brfn-incident-save-assessment", case | unauth | {
            "riskFinding": "confirmed", "customerImpactPossible": True,
            "findings": "Single damaged jar", "evidenceReferences": [],
            "suspensionApproved": False, "approvedProductId": "PROD-01",
            "approvedBy": "demo", "restrictionReason": "Single transport-damaged jar; batch cleared.",
        }, "95", "nosusp-a")
        self.assertEqual(saved["handover"]["saleStatus"], "available")
        row = self.db.execute(
            "SELECT data_json FROM case_records WHERE incident_id = ? AND kind = 'containment'",
            (case["incidentId"],),
        ).fetchone()
        self.assertIsNotNone(row)
        data = json.loads(row["data_json"])
        self.assertEqual((data["action"], data["productId"], data["saleStatus"], data["approvedBy"]),
                         ("notSuspended", "PROD-01", "available", "demo"))
        self.assertIn("transport-damaged", data["reason"])


if __name__ == "__main__":
    unittest.main()
