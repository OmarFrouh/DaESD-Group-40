import json
import sqlite3
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from communication_workers import CommunicationWorkers, build_plan
from database_cli import create_demo_database
from notification_adapter import NotificationAdapter, NotificationError
from notification_policy import read_demo_policy
from notification_workers import NotificationWorkers
from storage import CaseStore


class NotificationTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "case.sqlite"
        create_demo_database(self.path, "confirmed")
        self.store = CaseStore(self.path)
        self.addCleanup(self.store.close)
        self.adapter = NotificationAdapter(self.path)
        self.addCleanup(self.adapter.close)
        self.policy = read_demo_policy({"BRFN_NOTIFICATION_POLICY_PATH": "runtime/notification-demo.json"})
        self.worker = NotificationWorkers(self.store, self.adapter, self.policy)
        self.request = dict(
            operationId="op",
            incidentId="INC-DEMO-01",
            customerId="CUS-01",
            orderIds=["ORD-02", "ORD-01"],
            intendedAttempt=1,
            channel="email",
            destination="customer@brfn.example",
            message=dict(
                version="v1", purpose="concern", subject="Fictional concern", body="Local simulation only."
            ),
        )

    def caller(self):
        return self.store.get_incident("INC-DEMO-01")

    def proof(self, element, submission, key="33"):
        c = self.caller()
        return dict(
            actorId="demo",
            auditLogKey=f"1-{key}",
            timestamp="2026-01-01T12:00:00Z",
            processInstanceKey="11",
            elementInstanceKey="22",
            userTaskKey=key,
            elementId=element,
            incidentId=c["incidentId"],
            incidentRevision=c["incidentRevision"],
            submission=submission,
        )

    def prepare(self):
        caller = self.caller()
        workers = CommunicationWorkers(self.store)
        plan = workers.assess({**caller, **workers.load(caller)})["bPlan"]
        draft = dict(messageSummary="Fictional product concern.", notificationChannel="email")
        return {**caller, "bPlan": plan, "bMessageDraft": draft}, self.proof("PrepareCommunication", draft)

    def count(self, table):
        db = sqlite3.connect(self.path)
        try:
            return db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        finally:
            db.close()

    def test_journal_reopens_and_replays_immutable_request(self):
        first = self.adapter.invoke(self.request)
        other = NotificationAdapter(self.path)
        self.addCleanup(other.close)
        self.assertEqual(other.invoke({**self.request, "orderIds": ["ORD-01", "ORD-02"]}, "failed"), first)
        for changes, code in [
            ({"destination": "changed@brfn.example"}, "operationConflict"),
            ({"message": {**self.request["message"], "body": "Changed"}}, "operationConflict"),
            ({"orderIds": ["ORD-01", "ORD-01"]}, "validationError"),
            ({"destination": "actual@example.net"}, "validationError"),
        ]:
            with self.assertRaises(NotificationError) as caught:
                other.invoke({**self.request, **changes})
            self.assertEqual(caught.exception.code, code)
        self.assertEqual(self.count("notification_operations"), 1)
        self.assertEqual(self.count("notification_invocations"), 2)
        self.assertEqual(self.caller()["incidentRevision"], 3)

    def test_journal_interrupt_before_and_after_commit(self):
        with self.assertRaises(NotificationError):
            self.adapter.invoke(self.request, "interruptBeforeCommit")
        self.assertEqual(self.count("notification_operations"), 0)
        script = """import json, sys
from notification_adapter import NotificationAdapter, NotificationError
adapter=NotificationAdapter(sys.argv[1])
try: adapter.invoke(json.loads(sys.argv[2]), 'interruptAfterCommit')
except NotificationError as error: sys.exit(23 if error.code == 'acceptanceUnknown' else 4)
"""
        result = subprocess.run(
            [sys.executable, "-c", script, str(self.path), json.dumps(self.request)],
            cwd=Path(__file__).parent,
            timeout=10,
        )
        self.assertEqual(result.returncode, 23)
        self.assertEqual(self.adapter.invoke(self.request)["outcome"], "accepted")
        self.assertEqual(self.count("notification_operations"), 1)
        self.assertEqual(self.count("notification_invocations"), 2)
        self.assertEqual(self.caller()["incidentRevision"], 3)

    def test_concurrent_send_returns_one_terminal_outcome(self):
        def invoke(control):
            adapter = NotificationAdapter(self.path)
            try:
                return adapter.invoke(self.request, control)
            finally:
                adapter.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = pool.map(invoke, ["failed", "accepted"])
        self.assertEqual(first, second)
        self.assertEqual(self.count("notification_operations"), 1)
        self.assertEqual(self.count("notification_invocations"), 2)

    def test_unknown_stays_blocked_until_explicit_resolution(self):
        for control in ["acceptanceUnknown", "accepted"]:
            with self.assertRaises(NotificationError) as caught:
                self.adapter.invoke(self.request, control)
            self.assertEqual(caught.exception.code, "acceptanceUnknown")
        self.assertEqual(self.adapter.unresolved("INC-DEMO-01"), ["op"])
        with self.assertRaises(ValueError):
            self.adapter.reconcile("op", "accepted", {"explanation": ""})
        result = self.adapter.reconcile("op", "failed", {"explanation": "Verified fictional refusal."})
        self.assertEqual(self.adapter.invoke(self.request), result)
        self.assertEqual(self.adapter.unresolved("INC-DEMO-01"), [])

    def test_worker_partial_failure_and_terminal_replay(self):
        self.worker.controls = {"CUS-02": "serviceUnavailable"}
        args = self.prepare()
        first = self.worker.send(*args)["bSend"]
        self.assertEqual(first["diagnosticCode"], "serviceUnavailable")
        self.assertEqual(first["savedRevision"], 5)
        self.worker.controls = {}
        second = self.worker.send(*args)["bSend"]
        self.assertEqual(second["route"], "review")
        self.assertEqual(self.worker.send(*args)["bSend"], second)
        self.assertEqual(len(self.store.list_records("INC-DEMO-01", "notificationAttempt")), 2)
        self.assertEqual(self.count("notification_invocations"), 3)
        self.assertIn("contactCompletionPolicy", self.caller()["handover"]["outstandingActions"])

    def test_operator_forged_plan_and_draft(self):
        value, proof = self.prepare()
        for args, code in [
            ((value, {**proof, "actorId": "unknown"}), "operatorNotPermitted"),
            (({**value, "bPlan": {**value["bPlan"], "targets": []}}, proof), "invalidPlan"),
            (({**value, "bMessageDraft": {}}, proof), "operatorContextMismatch"),
        ]:
            self.assertEqual(self.worker.send(*args)["bSend"]["diagnosticCode"], code)
        self.assertEqual(self.count("notification_operations"), 0)
        self.assertEqual(self.caller()["incidentRevision"], 3)

    def test_resume_frozen_batch_requires_same_content_and_policy(self):
        value, proof = self.prepare()
        self.worker.controls = {"CUS-01": "interruptAfterCommit"}
        first = self.worker.send(value, proof)["bSend"]
        self.assertEqual(first["diagnosticCode"], "acceptanceUnknown")
        draft = {**value["bMessageDraft"], "messageSummary": "New advice"}
        changed = {**value, "bMessageDraft": draft}
        self.assertEqual(
            self.worker.send(changed, {**proof, "submission": draft})["bSend"]["diagnosticCode"],
            "operationConflict",
        )
        policy = read_demo_policy(
            {"BRFN_NOTIFICATION_POLICY_PATH": "runtime/notification-accepted-demo.json"}
        )
        self.assertEqual(
            NotificationWorkers(self.store, self.adapter, policy).send(value, proof)["bSend"][
                "diagnosticCode"
            ],
            "operationConflict",
        )
        self.worker.controls = {}
        self.assertEqual(self.worker.send(value, proof)["bSend"]["route"], "review")
        self.assertEqual(self.count("notification_operations"), 2)

    def test_later_writes_require_new_preparation(self):
        args = self.prepare()
        self.worker.controls = {"CUS-02": "serviceUnavailable"}
        self.worker.send(*args)
        self.store.save_change(
            dict(
                incidentId="INC-DEMO-01",
                expectedRevision=5,
                operationId="unrelated",
                owner="A",
                changeKind="research",
                records=[],
            )
        )
        self.worker.controls = {}
        self.assertEqual(self.worker.send(*args)["bSend"]["diagnosticCode"], "staleRevision")
        fresh = self.prepare()
        self.assertEqual(self.worker.send(*fresh)["bSend"]["route"], "review")
        self.store.save_change(
            dict(
                incidentId="INC-DEMO-01",
                expectedRevision=8,
                operationId="later",
                owner="A",
                changeKind="research",
                records=[],
            )
        )
        self.assertEqual(self.worker.send(*fresh)["bSend"]["diagnosticCode"], "staleRevision")

    def submit(self, context, submission, key):
        args = (
            {**self.caller(), "bFollowUpSubmission": submission, "bFollowUpContext": context},
            {
                **self.proof("FollowUpContact", submission, key),
                "recipientRef": context["recipientRef"],
                "priorAttemptRef": context["priorAttemptRef"],
            },
        )
        return args, self.worker.follow_up(*args)["bFollowUp"]

    def test_failed_queue_progress_and_replay(self):
        self.worker.controls = {"CUS-01": "failed", "CUS-02": "failed"}
        sent = self.worker.send(*self.prepare())["bSend"]
        queue = sent["followUpContext"]
        submission = dict(
            followUpAction="escalate",
            followUpReason="Local escalation.",
            followUpOutcome="noContact",
            followUpEvidenceRef=None,
        )
        args, first = self.submit(queue, submission, "44")
        self.assertEqual(first["route"], "more")
        self.assertEqual(self.worker.follow_up(*args)["bFollowUp"], first)
        self.assertEqual(first["followUpContext"]["recipientRef"], "CUS-02")
        _, second = self.submit(first["followUpContext"], submission, "45")
        self.assertEqual(second["route"], "review")
        self.assertIn("followUp", self.caller()["handover"]["outstandingActions"])
        self.assertEqual(len(self.store.list_records("INC-DEMO-01", "followUp")), 2)

    def test_contact_evidence_must_cover_customer_orders_and_concern(self):
        self.worker.controls = {"CUS-01": "failed"}
        queue = self.worker.send(*self.prepare())["bSend"]["followUpContext"]
        submission = dict(
            followUpAction="manualContact",
            followUpReason="Recorded contact.",
            followUpOutcome="contactEvidenced",
            followUpEvidenceRef="PROOF",
        )
        self.assertEqual(
            self.submit(queue, {**submission, "followUpAction": "escalate"}, "44")[1]["diagnosticCode"],
            "invalidFollowUp",
        )
        self.assertEqual(self.submit(queue, submission, "45")[1]["diagnosticCode"], "contactEvidenceMissing")
        attempt = next(
            r
            for r in self.store.list_records("INC-DEMO-01", "notificationAttempt")
            if r["data"]["customerId"] == "CUS-01"
        )
        data = dict(
            evidenceType="customerContact",
            customerId="CUS-01",
            concernKey=attempt["data"]["concernKey"],
            orderIds=["ORD-01"],
        )
        for ref, orders, expected in [
            ("PARTIAL", ["ORD-01"], "recover"),
            ("PROOF", ["ORD-01", "ORD-02"], "review"),
        ]:
            self.store.save_change(
                dict(
                    incidentId="INC-DEMO-01",
                    expectedRevision=self.caller()["incidentRevision"],
                    operationId=ref,
                    owner="A",
                    changeKind="contactEvidence",
                    records=[dict(recordId=ref, kind="evidence", data={**data, "orderIds": orders})],
                )
            )
            self.assertEqual(
                self.submit(queue, {**submission, "followUpEvidenceRef": ref}, "46")[1]["route"], expected
            )
        self.assertEqual(
            build_plan(self.store.read_case("INC-DEMO-01"))["acceptedWithoutContact"], ["CUS-02"]
        )

    def test_targeted_repeat_preserves_prior_failures_and_flags_new_scope(self):
        policy = read_demo_policy(
            {"BRFN_NOTIFICATION_POLICY_PATH": "runtime/notification-accepted-demo.json"}
        )
        self.worker = NotificationWorkers(self.store, self.adapter, policy, {"CUS-02": "failed"})
        initial = self.worker.send(*self.prepare())["bSend"]
        self.assertEqual(initial["route"], "followUp")
        before = self.store.list_records("INC-DEMO-01", "notificationAttempt")
        review = dict(
            recordId="REVIEW",
            kind="reviewDecision",
            data=dict(
                reviewerAuthorised=True,
                decision="both",
                reviewedEvidenceReferences=[r["recordId"] for r in before],
            ),
            links=[dict(targetRecordId="WORK", relation="requestsWork")],
        )
        work = dict(
            recordId="WORK",
            kind="furtherWork",
            data=dict(action="both", communicationTargetIds=["CUS-02"], sourceReviewId="REVIEW"),
            links=[dict(targetRecordId="REVIEW", relation="authorisedBy")],
        )
        self.store.save_change(
            dict(
                incidentId="INC-DEMO-01",
                expectedRevision=7,
                operationId="review",
                owner="B",
                changeKind="requestedWork",
                records=[review, work],
            )
        )
        blocked = self.prepare()[0]["bPlan"]
        self.assertEqual(blocked["diagnosticCode"], "investigationFirstRequired")
        h = self.caller()["handover"]
        findings = h["findings"] + " Revised investigation."
        self.store.save_change(
            dict(
                incidentId="INC-DEMO-01",
                expectedRevision=8,
                operationId="investigate",
                owner="A",
                changeKind="investigation",
                handover={**h, "findings": findings},
                records=[
                    dict(
                        recordId="REINVESTIGATED",
                        kind="investigation",
                        data=dict(riskFinding="confirmed", findings=findings),
                        links=[dict(targetRecordId="WORK", relation="fulfilsWork")],
                    )
                ],
            )
        )
        args = self.prepare()
        self.assertEqual([t["customerId"] for t in args[0]["bPlan"]["targets"]], ["CUS-02"])
        self.worker.controls = {}
        resent = self.worker.send(*args)["bSend"]
        self.assertEqual(resent["route"], "followUp")
        self.assertEqual(
            resent["followUpContext"]["priorAttemptRef"], initial["followUpContext"]["priorAttemptRef"]
        )
        records = self.store.list_records("INC-DEMO-01", "notificationAttempt")
        self.assertEqual(len(records), 3)
        self.assertEqual(records[:2], before)
        snapshot = self.store.read_case("INC-DEMO-01")
        new_order = dict(orderId="ORD-04", fulfilmentStatus="fulfilled")
        snapshot["orders"].append({**snapshot["orders"][0], **new_order, "customerId": "CUS-03"})
        snapshot["incident"]["handover"]["orderLinks"].append(new_order)
        snapshot["records"].append(
            dict(
                recordId="NEWLOOKUP",
                revision=14,
                owner="A",
                kind="lookup",
                data=dict(
                    productId="PROD-01",
                    status="matched",
                    orderLinks=snapshot["incident"]["handover"]["orderLinks"],
                ),
            )
        )
        revised = build_plan(snapshot, policy["contactCompletion"])
        self.assertEqual(revised["route"], "review")
        self.assertEqual(revised["targets"], [])
        self.assertEqual(revised["scopeDecisionRequired"], dict(customerIds=["CUS-03"], orderIds=["ORD-04"]))

    def test_policies_require_explicit_config_and_named_operators(self):
        from notification_policy import parse_demo_policy, read_simulation_controls

        with self.assertRaises(ValueError):
            read_demo_policy({})
        self.assertTrue(parse_demo_policy({**self.policy, "groupBusinessPolicyAgreed": True})["groupBusinessPolicyAgreed"])
        self.assertFalse(parse_demo_policy({**self.policy, "groupBusinessPolicyAgreed": False})["groupBusinessPolicyAgreed"])
        for changes in [
            {"groupBusinessPolicyAgreed": "yes"},
            {"groupBusinessPolicyAgreed": None},
            {"simulationOnly": False},
            {"operatorIds": ["*"]},
            {"operatorIds": []},
            {"policyId": "unapproved"},
            {"contactCompletion": "acceptedSendingWithResolvedFollowUp"},
        ]:
            with self.assertRaises(ValueError):
                parse_demo_policy({**self.policy, **changes})
        self.assertEqual(
            read_simulation_controls({"BRFN_NOTIFICATION_SCENARIO": "mixed"}), {"CUS-02": "failed"}
        )
        with self.assertRaises(ValueError):
            read_simulation_controls({"BRFN_NOTIFICATION_SCENARIO": "unconfigured"})
