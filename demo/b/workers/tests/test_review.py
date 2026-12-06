import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from communication_workers import CommunicationWorkers
from database_cli import create_demo_database
from indexed_read import read_after_indexing
from operator_completion import DISPLAY, completion_evidence_retry, read_operator_completion
from review_policy import read_review_policy
from review_workers import ReviewWorkers
from reviewer_evidence import CompletionEvidencePending, decode_audit_page, read_trusted_completion, select_trusted_completion
from storage import CaseStore

DEMO = Path(__file__).resolve().parents[3]
SCOPE = dict(processInstanceKey="1001", elementInstanceKey="1002", userTaskKey="1003")
AUDIT = dict(**SCOPE, auditLogKey="1-1004", entityType="USER_TASK", operationType="COMPLETE", category="USER_TASKS",
             result="SUCCESS", actorType="USER", actorId="demo", timestamp="2026-11-11T09:00:00Z")


class AuditTests(unittest.TestCase):
    def test_completion_scope_and_actor(self):
        self.assertEqual(select_trusted_completion([AUDIT], SCOPE)["actorId"], "demo")
        for key in (*SCOPE, "operationType", "result", "category", "entityType"):
            with self.subTest(key=key), self.assertRaises(CompletionEvidencePending):
                select_trusted_completion([{**AUDIT, key: "other"}], SCOPE)
        for key, value in (("actorId", " "), ("actorType", "CLIENT"), ("timestamp", "bad"), ("auditLogKey", "")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                select_trusted_completion([{**AUDIT, key: value}], SCOPE)
        with self.assertRaisesRegex(ValueError, "Multiple"):
            select_trusted_completion([AUDIT, {**AUDIT, "actorType": "CLIENT"}], SCOPE)

    def test_incomplete_audit_page(self):
        page = dict(items=[AUDIT], page=dict(totalItems=2, hasMoreTotalItems=False))
        client = Mock()
        client.request.return_value = page
        with self.assertRaisesRegex(ValueError, "truncated"):
            read_trusted_completion(client, SCOPE)
        for key, value in (("auditLogKey", "123"), ("userTaskKey", "-1"), ("actorId", 3)):
            with self.subTest(key=key), self.assertRaises((TypeError, ValueError)):
                decode_audit_page({**page, "items": [{**AUDIT, key: value}]})

    def test_index_and_job_retry(self):
        missing = RuntimeError("not indexed")
        missing.status = 404
        read = Mock(side_effect=[missing, {"state": "ACTIVE"}])
        self.assertEqual(read_after_indexing(read), {"state": "ACTIVE"})
        for status in (401, 403, 404, 500):
            error = RuntimeError("failed")
            error.status = status
            read = Mock(side_effect=error)
            with self.assertRaises(RuntimeError):
                read_after_indexing(read, 0)
            read.assert_called_once()
        self.assertEqual(completion_evidence_retry(CompletionEvidencePending("pending"), 3)["retries"], 2)
        self.assertIsNone(completion_evidence_retry(CompletionEvidencePending("pending"), 1))
        self.assertIsNone(completion_evidence_retry(ValueError("invalid"), 3))

    def test_correlates_form_and_reads_truncated_variable(self):
        case = dict(incidentId="INC", incidentRevision=3)
        submission = dict(reviewDecision="closed", requestedWork=None, reviewReason="Verified.")
        fields = {**case, **submission, **dict.fromkeys(DISPLAY, "saved")}
        variables = [dict(name=k, variableKey=str(i), value=json.dumps(v), isTruncated=k == "reviewReason")
                     for i, (k, v) in enumerate(fields.items())]
        service = dict(processInstanceKey="1001", state="ACTIVE", elementId="ValidateAndSaveReview", startDate=AUDIT["timestamp"])
        task = dict(**SCOPE, completionDate=AUDIT["timestamp"])
        client = Mock()
        client.request.side_effect = [service, {"items": [task]}, {"items": variables}, {"value": '"Verified."'},
                                      dict(items=[AUDIT], page=dict(totalItems=1, hasMoreTotalItems=False))]
        proof = read_operator_completion(client, "1001", "AuthorisedReview", submission, "1009", case, 0)
        self.assertEqual(proof["submission"], submission)
        self.assertEqual(proof["reviewContext"], dict.fromkeys(DISPLAY, "saved"))
        for responses, expected in (([{**service, "state": "COMPLETED"}], ValueError),
                                    ([service, {"items": [task, task]}], ValueError),
                                    ([service, {"items": []}], CompletionEvidencePending)):
            client.request.side_effect = responses
            with self.assertRaises(expected):
                read_operator_completion(client, "1001", "AuthorisedReview", submission, "1009", case, 0)


class CaseReviewTests(unittest.TestCase):
    def case(self, profile, accepted=False):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "case.sqlite"
        create_demo_database(path, profile)
        self.store = CaseStore(path)
        self.addCleanup(self.store.close)
        source = json.loads((DEMO / "b/examples/handover-inputs" / (profile + ".json")).read_text(encoding="utf-8"))
        self.incident = source["incidentId"]
        self.comms = CommunicationWorkers(self.store)
        self.worker = ReviewWorkers(self.store, read_review_policy({"BRFN_REVIEW_POLICY_PATH":
            "runtime/review-accepted-demo.json" if accepted else "runtime/review-demo.json"}))
        if profile == "no-matches":
            plan = self.comms.assess({**source, **self.comms.load(source)})
            self.assertEqual(self.comms.record_no_recipients({**source, **plan})["bZero"]["status"], "saved")

    def request(self, decision="closed", work=None):
        caller = self.store.get_incident(self.incident)
        evidence = self.worker.assemble(caller)["bEvidence"]
        self.assertEqual(evidence["status"], "ready", evidence)
        submission = dict(reviewDecision=decision, requestedWork=work, reviewReason="Review of saved records.")
        proof = dict(**select_trusted_completion([AUDIT], SCOPE), elementId="AuthorisedReview", incidentId=self.incident,
                     incidentRevision=caller["incidentRevision"], submission=submission, reviewContext=evidence["reviewContext"])
        return {**caller, "bReviewSubmission": submission, "bEvidence": evidence}, proof

    def test_saved_zero_closure_replays_once_and_later_revision_invalidates_replay(self):
        self.case("no-matches")
        request, proof = self.request()
        result = self.worker.review(request, proof)["bReview"]
        self.assertEqual(result["result"]["action"], "closed", result)
        self.assertEqual(self.worker.review(request, proof)["bReview"], result)
        self.assertEqual(len(self.store.list_records(self.incident, "reviewDecision")), 1)
        self.assertEqual(self.store.get_incident(self.incident)["state"], "open")
        self.store.save_change(dict(incidentId=self.incident, expectedRevision=result["savedRevision"], owner="A",
                                    changeKind="testUpdate", operationId="update", records=[]))
        self.assertEqual(self.worker.review(request, proof)["bReview"]["diagnosticCode"], "staleReviewReplay")

    def test_authority_and_display(self):
        self.case("review-only")
        request, proof = self.request()
        for edit in ({"actorId": "other"}, {"incidentId": "OTHER"}, {"elementId": "PrepareCommunication"},
                     {"auditLogKey": ""}, {"reviewContext": {}}, {"incidentRevision": 99}):
            with self.subTest(edit=edit):
                self.assertEqual(self.worker.review(request, {**proof, **edit})["bReview"]["route"], "recover")
        self.assertFalse(self.store.list_records(self.incident, "reviewDecision"))
        result = self.worker.review(request, proof)["bReview"]
        self.assertEqual(result["route"], "correct")
        self.assertIn("CUS-01/ORD-01", result["feedback"])

    def test_accepted_sending_policy(self):
        self.case("review-only", accepted=True)
        request, proof = self.request()
        self.assertEqual(self.worker.review(request, proof)["bReview"]["result"]["action"], "closed")
        saved = self.store.list_records(self.incident, "reviewDecision")[0]["data"]
        self.assertTrue(saved["authority"]["groupBusinessPolicyAgreed"])

    def test_combined_work(self):
        self.case("review-only")
        invalid, proof = self.request("both", "Recheck evidence.")
        self.assertEqual(self.worker.review(invalid, proof)["bReview"]["diagnosticCode"], "combinedWorkRequired")
        req, proof = self.request("both", "Investigation: Check evidence.\nCommunication: Explain findings.\nRecipients: CUS-02")
        result = self.worker.review(req, proof)["bReview"]
        work = self.store.list_records(self.incident, "furtherWork")[0]
        self.assertEqual(work["recordId"], result["result"]["furtherWorkRef"])
        self.assertEqual(work["data"]["executionOrder"], ["investigation", "communication"])
        self.assertEqual(work["data"]["communicationTargetIds"], ["CUS-02"])

    def test_contact_evidence_per_order_supports_closure(self):
        self.case("review-only")
        records = []
        for attempt in self.store.list_records(self.incident, "notificationAttempt"):
            data = attempt["data"]
            evidence_id = "CONTACT-" + attempt["recordId"]
            records.append(dict(recordId=evidence_id, kind="followUp", data=dict(
                evidenceType="customerContact", customerId=data["customerId"], concernKey=data["concernKey"],
                orderIds=data["orderIds"], description="Fictional explicit prior-contact evidence.")))
            records.append(dict(recordId="FOLLOW-" + attempt["recordId"], kind="followUp", data=dict(
                customerId=data["customerId"], followUpAction="manualContact", followUpOutcome="contactEvidenced", followUpEvidenceRef=evidence_id),
                links=[dict(targetRecordId=attempt["recordId"], relation="priorAttempt"), dict(targetRecordId=evidence_id, relation="contactEvidence")]))
        self.store.save_change(dict(incidentId=self.incident, expectedRevision=3, operationId="fictional-prior-contact",
                                    owner="B", changeKind="fictionalContactEvidence", records=records))
        request, proof = self.request()
        result = self.worker.review(request, proof)["bReview"]
        self.assertEqual(result["route"], "return", result)
        self.assertTrue(result["requiredActionsComplete"])

    def test_replacement_communication_preserves_work_and_recipients(self):
        self.case("review-only")
        for customer, key in (("CUS-01", "3001"), ("CUS-02", "3002")):
            req, proof = self.request("communication", f"Clarify instructions.\nRecipients: {customer}")
            proof.update(userTaskKey=key, auditLogKey=f"1-{key}")
            self.assertEqual(self.worker.review(req, proof)["bReview"]["route"], "communication")
        first, second = self.store.list_records(self.incident, "furtherWork")
        self.assertEqual(second["data"]["carriedForwardWorkRefs"], [first["recordId"]])
        self.assertEqual(second["data"]["communicationTargetIds"], ["CUS-01", "CUS-02"])
        self.assertEqual(len(second["data"]["communicationActions"]), 2)

    def test_concurrent_journal_update_requires_recovery(self):
        self.case("no-matches")
        req, proof = self.request()
        original_save = self.store.save_change

        def save_after_journal_change(change, validate):
            self.store.db.execute("INSERT INTO notification_operations VALUES (?, ?, ?, ?, NULL, ?)",
                                  ("RACING", self.incident, "{}", "prepared", AUDIT["timestamp"]))
            return original_save(change, validate)

        self.store.save_change = save_after_journal_change
        result = self.worker.review(req, proof)["bReview"]
        self.assertEqual(result["route"], "recover")
        self.assertEqual(self.store.get_incident(self.incident)["incidentRevision"], 4)
        self.assertEqual(self.store.db.execute("SELECT count(*) FROM notification_operations").fetchone()[0], 1)
        self.assertFalse(self.store.list_records(self.incident, "reviewDecision"))

    def test_confirmed_without_suspension_allows_closure_only_with_authorised_decision(self):
        self.case("review-only", accepted=True)
        # Switch this isolated fixture to an available listing without a saved notSuspended decision.
        self.store.db.execute("UPDATE products SET sale_status = 'available' WHERE product_id = 'PROD-01'")
        caller = self.store.get_incident(self.incident)
        available_handover = {**caller["handover"], "saleStatus": "available"}
        self.store.save_change(dict(
            incidentId=self.incident, expectedRevision=caller["incidentRevision"], owner="A",
            operationId="set-available-no-decision", changeKind="testUpdate", handover=available_handover, records=[],
        ))
        # Without a recorded notSuspended decision, closure is still blocked.
        blocked_req, blocked_proof = self.request()
        blocked = self.worker.review(blocked_req, blocked_proof)["bReview"]
        self.assertEqual(blocked["route"], "correct")
        self.assertIn("no-suspension decision", blocked["feedback"])
        # Record an authorised notSuspended containment decision matching the actual product and sale status.
        caller = self.store.get_incident(self.incident)
        self.store.save_change(dict(
            incidentId=self.incident, expectedRevision=caller["incidentRevision"], owner="A",
            operationId="record-no-suspension", changeKind="containmentDecision", handover=available_handover,
            records=[dict(recordId="CONTAINMENT-NOSUSP", kind="containment", data=dict(
                productId="PROD-01", producerId="SUP-01", action="notSuspended",
                saleStatus="available", approvedBy="demo",
                reason="Isolated transport damage; remaining stock verified safe.",
            ))],
        ))
        ok_req, ok_proof = self.request()
        closed = self.worker.review(ok_req, ok_proof)["bReview"]
        self.assertEqual(closed["route"], "return", closed)
        self.assertEqual(closed["result"]["action"], "closed")
        self.assertTrue(closed["requiredActionsComplete"])
