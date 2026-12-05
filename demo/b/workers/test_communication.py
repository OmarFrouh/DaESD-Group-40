import itertools
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from communication_workers import CommunicationWorkers, build_plan, CheckFailure
from database_cli import create_demo_database
from storage import CaseStore


class CommunicationTests(unittest.TestCase):
    def fixture(self, profile="confirmed"):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "case.sqlite"
        create_demo_database(path, profile)
        store = CaseStore(path)
        self.addCleanup(store.close)
        caller = json.loads(
            (Path(__file__).parent.parent / "examples" / "handover-inputs" / f"{profile}.json").read_text(encoding="utf-8")
        )
        return store, caller, CommunicationWorkers(store)

    def test_load_checks_contract_and_revision(self):
        _, caller, workers = self.fixture()
        for change, status in [
            ({}, "loaded"),
            ({"incidentRevision": "3"}, "invalidInput"),
            ({"incidentRevision": 2}, "stale"),
            ({"incidentId": "missing"}, "missingIncident"),
            ({"handover": {**caller["handover"], "riskFinding": "noRisk"}}, "failed"),
        ]:
            self.assertEqual(workers.load({**caller, **change})["bLoad"]["status"], status)

    def test_assess_uses_current_revision(self):
        store, caller, workers = self.fixture()
        loaded = workers.load(caller)
        self.advance(store, caller)
        self.assertEqual(workers.assess({**caller, **loaded})["bPlan"]["diagnosticCode"], "staleRevision")

    def advance(self, store, caller):
        store.save_change(
            dict(
                incidentId=caller["incidentId"],
                expectedRevision=store.get_incident(caller["incidentId"])["incidentRevision"],
                owner="A",
                operationId="intervening",
                changeKind="investigation",
                records=[],
            )
        )

    def test_order_grouping_and_permutation(self):
        _, caller, workers = self.fixture()
        h = caller["handover"]
        value = {**caller, **workers.load(caller)}
        plan = workers.assess(value)["bPlan"]
        self.assertEqual(
            [(r["customerId"], [l["orderId"] for l in r["orderLinks"]]) for r in plan["targets"]],
            [("CUS-01", ["ORD-01", "ORD-02"]), ("CUS-02", ["ORD-03"])],
        )
        for links in itertools.permutations(h["orderLinks"]):
            self.assertEqual(
                workers.assess({**value, "handover": {**h, "orderLinks": list(links) * 2}})["bPlan"], plan
            )
        bad = {**h, "orderLinks": [*h["orderLinks"], {"orderId": "ORD-01", "fulfilmentStatus": None}]}
        self.assertEqual(
            workers.load({**caller, "handover": bad})["bLoad"]["diagnosticCode"], "conflictingOrderLinks"
        )

    def test_both_modes_and_incomplete_lookup_profiles(self):
        for profile, route in [
            ("undetermined", "prepare"),
            ("lookup-failed", "failed"),
            ("lookup-not-run", "failed"),
            ("review-only", "review"),
        ]:
            store, caller, workers = self.fixture(profile)
            for mode in ("reviewOnly", "communicationAndReview"):
                value = {**caller, "handoverMode": mode}
                plan = workers.assess({**value, **workers.load(value)})["bPlan"]
                self.assertEqual(plan["route"], route)
                if route == "failed":
                    self.assertEqual(
                        plan["diagnosticCode"],
                        "lookupFailed" if profile == "lookup-failed" else "lookupNotRun",
                    )
                if route == "prepare":
                    self.assertEqual(plan["prepareContext"]["concernStatus"], "Suspected concern")
                if route == "review":
                    self.assertFalse(plan["communicationComplete"])
                    self.assertEqual(plan["acceptedWithoutContact"], ["CUS-01", "CUS-02"])

    def test_zero_assessment_replay_and_staleness(self):
        store, caller, workers = self.fixture("no-matches")
        plan = workers.assess({**caller, **workers.load(caller)})["bPlan"]
        for changes in ({"targets": [{}]}, {"zeroRecordId": "forged"}, {"criteria": {}}):
            self.assertEqual(
                workers.record_no_recipients({**caller, "bPlan": {**plan, **changes}})["bZero"]["status"],
                "failed",
            )
        value = {**caller, "bPlan": plan}
        result = workers.record_no_recipients(value)["bZero"]
        self.assertEqual(result["savedRevision"], 4)
        self.assertEqual(workers.record_no_recipients(value)["bZero"], result)
        saved = store.read_case(caller["incidentId"])
        self.assertTrue(
            any(
                l["relation"] == "basedOnLookup"
                and l["targetRecordId"] == plan["criteria"]["lookupEvidenceRef"]
                for l in saved["links"]
            )
        )
        self.assertTrue(build_plan(saved)["communicationComplete"])
        self.advance(store, caller)
        self.assertEqual(workers.record_no_recipients(value)["bZero"]["diagnosticCode"], "staleRevision")

    def test_history_reconciles_unknown_or_invalid_attempts(self):
        store, caller, _ = self.fixture("review-only")
        saved = store.read_case(caller["incidentId"])
        attempt = next(r for r in saved["records"] if r["kind"] == "notificationAttempt")
        original = attempt["data"].copy()
        for changed, code in [
            ({"orderIds": ["unrelated"]}, "invalidAttemptOrders"),
            ({"status": ["accepted"]}, "invalidAttemptHistory"),
            ({"status": "unknown", "concernKey": "earlier"}, "acceptanceUnresolved"),
            ({"operationId": ""}, "invalidAttemptHistory"),
        ]:
            attempt["data"] = {**original, **changed}
            with self.assertRaises(CheckFailure) as caught:
                build_plan(saved)
            self.assertEqual(caught.exception.code, code)
        attempt["data"] = original
        saved["incident"]["handover"]["findings"] += " Updated findings."
        self.assertEqual(len(build_plan(saved)["targets"]), 2)

    def test_evidence_history_listing_and_purchase_failures(self):
        for variant, code in [
            ("listing", "listingMismatch"),
            ("pending", "eligibilityPolicyRequired"),
            ("cleared", "clearedFindingPolicyRequired"),
            ("lookup", "lookupEvidenceMissing"),
            ("orders", "purchaseMismatch"),
        ]:
            store, caller, _ = self.fixture()
            saved = store.read_case(caller["incidentId"])
            if variant == "listing":
                saved["product"]["saleStatus"] = "available"
            if variant == "pending":
                saved["orders"][0]["fulfilmentStatus"] = "pending"
            if variant == "cleared":
                saved["incident"]["handover"]["riskFinding"] = "noRisk"
            if variant == "lookup":
                saved["records"] = [r for r in saved["records"] if r["kind"] != "lookup"]
            if variant == "orders":
                saved["orders"].pop()
            with self.assertRaises(CheckFailure) as caught:
                build_plan(saved)
            self.assertEqual(caught.exception.code, code)

    def test_partial_contact_evidence_covers_only_its_linked_orders(self):
        store, caller, _ = self.fixture("review-only")
        snapshot = store.read_case(caller["incidentId"])
        first, second = [r for r in snapshot["records"] if r["kind"] == "notificationAttempt"]
        for attempt in (first, second):
            ref = "CONTACT-" + attempt["recordId"]
            data = dict(
                customerId=attempt["data"]["customerId"],
                evidenceType="customerContact",
                concernKey=attempt["data"]["concernKey"],
                orderIds=attempt["data"]["orderIds"][:1],
                followUpAction="manualContact",
                followUpOutcome="contactEvidenced",
                followUpEvidenceRef=ref,
            )
            snapshot["records"].append(dict(recordId=ref, kind="followUp", owner="B", revision=4, data=data))
            snapshot["links"].extend(
                [
                    dict(sourceRecordId=ref, targetRecordId=attempt["recordId"], relation="priorAttempt"),
                    dict(sourceRecordId=ref, targetRecordId=ref, relation="contactEvidence"),
                ]
            )
        plan = build_plan(snapshot)
        self.assertFalse(plan["communicationComplete"])
        self.assertEqual(plan["acceptedWithoutContact"], ["CUS-01"])
        self.assertEqual(plan["followUpTargets"][0]["customerId"], "CUS-01")
        partial = next(
            r for r in snapshot["records"] if r["kind"] == "followUp" and r["data"]["customerId"] == "CUS-01"
        )
        partial["data"]["orderIds"] = first["data"]["orderIds"]
        self.assertTrue(build_plan(snapshot)["communicationComplete"])
        partial["data"]["followUpAction"] = ["manualContact"]
        self.assertFalse(build_plan(snapshot)["communicationComplete"])

    def test_missing_prior_results_attempts_and_investigation_evidence(self):
        for missing, code in [
            ("results", "missingPriorResults"),
            ("attempts", "missingPriorAttempts"),
            ("evidence", "missingEvidence"),
        ]:
            store, caller, workers = self.fixture("review-only")
            h = caller["handover"]
            records = []
            if missing == "attempts":
                records = [dict(recordId="ORPHAN", kind="notificationResults", data={})]
                h = {**h, "notificationResultsRef": "ORPHAN"}
            if missing == "results":
                h = {**h, "notificationResultsRef": "MISSING"}
            if missing == "evidence":
                h = {**h, "evidenceReferences": ["MISSING"]}
            store.save_change(
                dict(
                    incidentId=caller["incidentId"],
                    expectedRevision=caller["incidentRevision"],
                    owner="A" if missing == "evidence" else "B",
                    operationId="missing",
                    changeKind="caseCheck",
                    handover=h,
                    records=records,
                )
            )
            self.assertEqual(
                workers.load(store.get_incident(caller["incidentId"]))["bLoad"]["diagnosticCode"], code
            )

    def test_recovery_reload_refreshes_revision_and_handover_only_with_acknowledged_note(self):
        store, caller, workers = self.fixture()
        repaired_handover = {**caller["handover"], "findings": "Repaired saved findings."}
        store.save_change(
            dict(
                incidentId=caller["incidentId"],
                expectedRevision=caller["incidentRevision"],
                owner="A",
                operationId="repair-case",
                changeKind="repair",
                handover=repaired_handover,
                records=[],
            )
        )
        # Without explicit recovery acknowledgement and a non-blank note, stale revision is still rejected.
        self.assertEqual(workers.load(caller)["bLoad"]["status"], "stale")
        self.assertEqual(
            workers.load({**caller, "bRecoveryAcknowledged": True, "recoveryNote": "   "})["bLoad"]["status"],
            "stale",
        )
        self.assertEqual(
            workers.load({**caller, "bRecoveryAcknowledged": False, "recoveryNote": "Repaired in SQLite"})["bLoad"]["status"],
            "stale",
        )
        # With both bRecoveryAcknowledged=True and a non-blank recoveryNote, LoadIncident refreshes snapshot.
        loaded = workers.load({
            **caller, "bRecoveryAcknowledged": True, "recoveryNote": "Repaired saved findings and synced revision.",
        })
        b_load = loaded["bLoad"]
        self.assertEqual(b_load["status"], "loaded")
        self.assertEqual(b_load["snapshot"]["incidentRevision"], caller["incidentRevision"] + 1)
        self.assertEqual(b_load["snapshot"]["handover"]["findings"], "Repaired saved findings.")
        # Downstream AssessCommunication succeeds with the refreshed revision and handover.
        refreshed = {
            **caller,
            "incidentRevision": b_load["snapshot"]["incidentRevision"],
            "handover": b_load["snapshot"]["handover"],
            "bLoad": b_load,
        }
        self.assertEqual(workers.assess(refreshed)["bPlan"]["route"], "prepare")
        # Downstream strict staleness check still catches another intervening change.
        self.advance(store, refreshed)
        self.assertEqual(workers.assess(refreshed)["bPlan"]["diagnosticCode"], "staleRevision")
