"""SQLite-backed handlers for the first Functionality A path."""

import json
from datetime import datetime, timezone
from hashlib import sha256
from uuid import uuid4


class InvalidDecision(ValueError):
    pass


class StaleRevision(InvalidDecision):
    pass


def required_text(values, key):
    value = values.get(key)
    if not isinstance(value, str) or not value.strip():
        raise InvalidDecision(f"{key} must contain text")
    return value.strip()


def string_list(values, key):
    value = values.get(key, [])
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise InvalidDecision(f"{key} must be a list of strings")
    return value


def new_ref(prefix):
    return f"{prefix}-{uuid4().hex}"


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))


def initial_handover():
    return {
        "productId": None, "producerId": None, "orderLookupStatus": "notRun",
        "orderLinks": [], "riskFinding": "undetermined", "findings": "",
        "evidenceReferences": [], "uncertainties": [], "outstandingActions": [],
        "saleStatus": "unknown", "notificationResultsRef": None,
    }


class AWorker:
    def __init__(self, db, b_process_id="BRFN_FunctionalityB", early_closure_policy="reviewInA"):
        self.db = db
        self.b_process_id = b_process_id
        self.early_closure_policy = early_closure_policy
        self.handlers = {
            "brfn-incident-open": self.open_incident,
            "brfn-product-lookup": self.lookup_product,
            "brfn-producer-lookup": self.lookup_producer,
            "brfn-order-lookup": self.lookup_orders,
            "brfn-evidence-request-save": self.save_request,
            "brfn-producer-request-send": self.send_request,
            "brfn-evidence-response-save": self.save_response,
            "brfn-evidence-gaps-save": self.save_gaps,
            "brfn-listing-suspend": self.suspend_listing,
            "brfn-incident-save-assessment": self.save_assessment,
            "brfn-followup-decision-save": self.save_follow_up,
            "brfn-incident-load-return": self.load_return,
            "brfn-incident-early-review-save": self.early_review,
            "brfn-incident-verify-b-outcome": self.verify_b_outcome,
            "brfn-reporter-outcome-send": self.send_reporter_outcome,
            "brfn-reporter-progress-send": self.send_reporter_progress,
        }
        self.read_only = {"brfn-product-lookup", "brfn-producer-lookup", "brfn-order-lookup"}

    def handle(self, job_type, values, job_key, process_key):
        handler = self.handlers[job_type]
        if job_type in self.read_only:
            return handler(values)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            self.operation_id = "A:job:" + job_key
            input_json = encode(values)
            receipt = self.db.execute(
                "SELECT * FROM worker_receipts WHERE job_key = ?", (job_key,)
            ).fetchone()
            if receipt:
                if (receipt["job_type"], receipt["process_instance_key"], encode(json.loads(receipt["input_json"]))) != (
                    job_type, process_key, input_json,
                ):
                    raise InvalidDecision("Job key already belongs to a different operation")
                result = json.loads(receipt["result_json"])
            else:
                if job_type == "brfn-incident-open":
                    result = handler(values, process_key)
                elif job_type in {"brfn-incident-verify-b-outcome", "brfn-incident-load-return",
                                  "brfn-reporter-outcome-send", "brfn-reporter-progress-send"}:
                    result = handler(values, process_key)
                else:
                    if job_type == "brfn-followup-decision-save" and type(values.get("reconciledRevision")) is int:
                        values = values | {"incidentRevision": values["reconciledRevision"]}
                    case = self.current_incident(values, process_key)
                    result = handler(values, case)
                self.db.execute(
                    "INSERT INTO worker_receipts VALUES (?, ?, ?, ?, ?)",
                    (job_key, process_key, job_type, input_json, encode(result)),
                )
            self.db.commit()
            return result
        except BaseException:
            self.db.rollback()
            raise

    def owned_case(self, values, process_key):
        return self.db.execute(
            """SELECT i.*, a.sent_revision, a.pending_work_ref
            FROM incidents i JOIN a_incident_processes a USING (incident_id)
            WHERE i.incident_id = ? AND a.process_instance_key = ?""",
            (values.get("incidentId"), process_key),
        ).fetchone()

    def current_incident(self, values, process_key):
        case = self.owned_case(values, process_key)
        if not case or case["state"] == "closed":
            raise InvalidDecision("No open incident owned by this A process instance")
        if type(values.get("incidentRevision")) is not int or case["revision"] != values["incidentRevision"]:
            raise StaleRevision("Reload the current incident before saving")
        return case

    def advance(self, case, event, details, *, handover=None, mode=None, state=None, records=()):
        revision = case["revision"] + 1
        snapshot = json.loads(case["handover_json"]) if handover is None else handover
        updated = self.db.execute("""
            UPDATE incidents SET revision = ?, handover_json = ?, handover_mode = ?, state = ?
            WHERE incident_id = ? AND revision = ?
        """, (revision, encode(snapshot), mode or case["handover_mode"], state or case["state"],
              case["incident_id"], case["revision"]))
        if updated.rowcount != 1:
            raise StaleRevision("Incident changed before save")
        self.record_change(case["incident_id"], revision, event, details, records)
        return {"incidentRevision": revision}

    def record_change(self, incident_id, revision, event, details, records):
        timestamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        self.db.execute("""
            INSERT INTO case_changes (incident_id, revision, operation_id, owner, change_kind, request_json, created_at)
            VALUES (?, ?, ?, 'A', ?, ?, ?)
        """, (incident_id, revision, self.operation_id, event, encode(details), timestamp))
        for record_id, kind, data, _ in records:
            self.db.execute("""
                INSERT INTO case_records (record_id, incident_id, revision, owner, kind, data_json)
                VALUES (?, ?, ?, 'A', ?, ?)
            """, (record_id, incident_id, revision, kind, encode(data)))
        for record_id, _, _, links in records:
            self.db.executemany("""
                INSERT INTO case_record_links (incident_id, source_record_id, target_record_id, relation)
                VALUES (?, ?, ?, ?)
            """, ((incident_id, record_id, target, relation) for target, relation in links))

    def record(self, incident_id, reference, kind, owner=None, revision=None):
        return self.db.execute("""
            SELECT * FROM case_records WHERE incident_id = ? AND record_id = ? AND kind = ?
            AND (? IS NULL OR owner = ?) AND (? IS NULL OR revision = ?)
        """, (incident_id, reference, kind, owner, owner, revision, revision)).fetchone()

    def has_link(self, incident_id, source, target, relation):
        return self.db.execute("""
            SELECT 1 FROM case_record_links
            WHERE incident_id = ? AND source_record_id = ? AND target_record_id = ? AND relation = ?
        """, (incident_id, source, target, relation)).fetchone() is not None

    def send_message(self, incident_id, purpose, subject_ref, role, recipient, body):
        """Record one simulated outbound message; a repeat for the same subject returns the first."""
        existing = self.db.execute(
            "SELECT message_id, incident_id FROM a_outbound_messages WHERE purpose = ? AND subject_ref = ?",
            (purpose, subject_ref),
        ).fetchone()
        if existing:
            if existing["incident_id"] != incident_id:
                raise InvalidDecision("The message subject already belongs to another incident")
            return existing["message_id"]
        message_id = new_ref("MSG")
        timestamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        self.db.execute("""
            INSERT INTO a_outbound_messages (message_id, incident_id, purpose, subject_ref, recipient_role,
                                             recipient_ref, channel, body_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'simulated', ?, ?)
        """, (message_id, incident_id, purpose, subject_ref, role, recipient, encode(body), timestamp))
        return message_id

    def send_reporter_outcome(self, values, process_key):
        """Tell the original reporter how the incident ended, after A has recorded an authorised closure."""
        case = self.owned_case(values, process_key)
        if not case or case["state"] != "closed":
            raise InvalidDecision("Send the reporter outcome only after an authorised closure")
        closure = self.db.execute("""
            SELECT change_kind, request_json FROM case_changes WHERE incident_id = ? AND revision = ?
        """, (case["incident_id"], case["revision"])).fetchone()
        outcomes = {"earlyClosureVerified": "closedNoRiskInA", "bClosureVerified": "closedAfterCustomerCommunication"}
        if not closure or closure["change_kind"] not in outcomes:
            raise InvalidDecision("The latest saved change is not an authorised closure")
        report = json.loads(self.db.execute("""
            SELECT data_json FROM reports WHERE incident_id = ? ORDER BY revision LIMIT 1
        """, (case["incident_id"],)).fetchone()["data_json"])
        snapshot = json.loads(case["handover_json"])
        outcome = outcomes[closure["change_kind"]]
        # The reply covers only this reporter's own concern: no other customers' orders or contact details.
        message = self.send_message(case["incident_id"], "reporterOutcome", report["reportId"],
                                    report["reporterRole"], report["reportId"], {
            "incidentId": case["incident_id"], "reportId": report["reportId"], "outcome": outcome,
            "riskFinding": snapshot["riskFinding"], "productId": snapshot["productId"],
            "saleStatus": snapshot["saleStatus"], "closedRevision": case["revision"],
            "authorisedReviewId": json.loads(closure["request_json"]).get("authorisedReviewId"),
            "followUp": f"If you are not satisfied, submit a follow-up concern quoting {case['incident_id']}.",
        })
        return {"reporterOutcomeRef": message, "reporterOutcome": outcome}

    def send_reporter_progress(self, values, process_key):
        """Tell the original reporter that the case is still open while producer evidence is awaited.

        Triggered by A's non-interrupting timer. It never changes the incident, and a repeat for the
        same report returns the first message, so a retried job cannot send twice. The timer runs on its
        own token, so the case may already be closed when this job runs (for example after a worker
        restart); the reporter then has the outcome, so no update is sent and the job still completes."""
        case = self.owned_case(values, process_key)
        if not case:
            raise InvalidDecision("Send a progress update only for an incident this process owns")
        if case["state"] != "open":
            return {"reporterProgressRef": None}
        report = json.loads(self.db.execute("""
            SELECT data_json FROM reports WHERE incident_id = ? ORDER BY revision LIMIT 1
        """, (case["incident_id"],)).fetchone()["data_json"])
        message = self.send_message(case["incident_id"], "reporterProgressUpdate", report["reportId"],
                                    report["reporterRole"], report["reportId"], {
            "incidentId": case["incident_id"], "reportId": report["reportId"], "status": "investigating",
            "waitingFor": "evidence",
            "message": ("We are still investigating your concern and gathering evidence, including any information "
                        "we need from the producer. We will send you the outcome when the case is decided; "
                        "you do not need to report it again."),
        })
        return {"reporterProgressRef": message}

    def open_incident(self, values, process_key):
        report_id = required_text(values, "reportId")
        role = required_text(values, "reporterRole")
        concern = required_text(values, "concern")
        if role not in {"administrator", "customer", "producer"}:
            raise InvalidDecision("Choose a valid reporter role")

        existing = self.db.execute("""
            SELECT a.process_instance_key, i.*, r.data_json
            FROM a_incident_processes a JOIN incidents i USING (incident_id)
            JOIN reports r ON r.incident_id = i.incident_id AND r.revision = 1
            WHERE a.report_id = ?
        """, (report_id,)).fetchone()
        report = {
            "reportId": report_id, "reporterRole": role, "concern": concern,
            "productReference": values.get("productReference") or None,
            "supportingEvidence": values.get("supportingEvidence") or None,
        }
        related = values.get("relatedIncidentId")
        if related is not None and not isinstance(related, str):
            raise InvalidDecision("relatedIncidentId must be text")
        related = (related or "").strip() or None
        related_status = "none"
        if related:
            # A follow-up or escalation opens a new case linked to the earlier one, so the earlier
            # outcome and its history stay unchanged. A reference that matches no saved incident
            # must not stop a food-safety report being recorded: keep the text for staff to link.
            if self.db.execute("SELECT 1 FROM incidents WHERE incident_id = ?", (related,)).fetchone():
                report["relatedIncidentId"] = related
                related_status = "linked"
            else:
                report["unmatchedIncidentReference"] = related
                related, related_status = None, "notFound"
        if existing:
            if (existing["process_instance_key"] != process_key or json.loads(existing["data_json"]) != report
                    or existing["revision"] != 1 or existing["state"] != "open"):
                raise InvalidDecision("Report already belongs to a saved case. Open that case to continue.")
            case_id, revision = existing["incident_id"], existing["revision"]
        else:
            if values.get("incidentId") or self.db.execute(
                "SELECT 1 FROM a_incident_processes WHERE process_instance_key = ?", (process_key,)
            ).fetchone():
                raise InvalidDecision("This A process already owns an incident")
            case_id, revision = new_ref("INC"), 1
            self.db.execute("""
                INSERT INTO incidents (incident_id, revision, state, handover_mode, handover_json)
                VALUES (?, ?, 'open', 'reviewOnly', ?)
            """, (case_id, revision, encode(initial_handover())))
            self.db.execute("""
                INSERT INTO a_incident_processes (incident_id, process_instance_key, report_id)
                VALUES (?, ?, ?)
            """, (case_id, process_key, report_id))
            self.record_change(case_id, revision, "reportRecorded", report, [
                (new_ref("REPORT"), "report", report, []),
            ])

        return {
            "incidentId": case_id, "incidentRevision": revision,
            "productStatus": "unresolved", "productId": None, "producerStatus": "unresolved", "producerId": None,
            "orderLookupStatus": "notRun", "orderLinks": [], "failedLookupStage": None,
            "requestId": None, "responseId": None, "evidenceCorrelationKey": None,
            "requestNeeded": False, "requestedQuestions": "", "producerRequestStatus": "notSent",
            "handoverNow": False, "waitForProducer": False, "customerImpactPossible": False,
            "riskFinding": "undetermined", "findings": "", "evidenceReferences": [],
            "uncertainties": [], "outstandingActions": [], "suspensionApproved": False,
            "saleStatus": "unknown", "restrictionEvidence": None, "reviewRequired": False,
            "communicationRequired": False, "returnToBRequired": False, "handoverMode": None,
            "handover": None, "notificationResultsRef": None, "followUpAction": None,
            "followUpReason": None, "followUpDecisionRef": None, "lastFollowUpDecisionRef": None,
            "bResult": None, "functionalityBProcessId": self.b_process_id,
            "relatedIncidentId": related, "relatedIncidentStatus": related_status,
        }

    def lookup_product(self, values):
        reference = values.get("productReference")
        if not isinstance(reference, str):
            return {"productStatus": "unresolved", "productId": None}
        row = self.db.execute("SELECT product_id FROM products WHERE product_id = ?", (reference.strip(),)).fetchone()
        return {"productStatus": "identified" if row else "unresolved", "productId": row["product_id"] if row else None}

    def lookup_producer(self, values):
        row = self.db.execute("""
            SELECT p.producer_id FROM products p JOIN producers s USING (producer_id)
            WHERE p.product_id = ?
        """, (values.get("productId"),)).fetchone()
        return {"producerStatus": "identified" if row else "unresolved", "producerId": row["producer_id"] if row else None}

    def lookup_orders(self, values):
        if not values.get("productId"):
            return {"orderLookupStatus": "notRun", "orderLinks": []}
        rows = self.db.execute("""
            SELECT o.order_id, o.fulfilment_status FROM orders o JOIN order_items i USING (order_id)
            WHERE i.product_id = ? ORDER BY o.order_id
        """, (values["productId"],))
        links = [{"orderId": row["order_id"], "fulfilmentStatus": row["fulfilment_status"]} for row in rows]
        return {"orderLookupStatus": "matched" if links else "noMatches", "orderLinks": links}

    def save_request(self, values, case):
        correction = values.get("correctedRequestedQuestions")
        if isinstance(correction, str) and correction.strip():
            values = values | {"requestedQuestions": correction}
        questions = required_text(values, "requestedQuestions")
        producer_id = required_text(values, "producerId")
        if self.lookup_producer(values)["producerId"] != producer_id:
            raise InvalidDecision("The request must go to the producer of the identified product")
        existing = self.db.execute("""
            SELECT request_id, correlation_key, status FROM evidence_requests
            WHERE incident_id = ? AND producer_id = ? AND questions = ? AND status != 'answered'
        """, (case["incident_id"], producer_id, questions)).fetchone()
        if existing:
            return {
                "incidentRevision": case["revision"], "requestId": existing["request_id"],
                "evidenceCorrelationKey": existing["correlation_key"],
            }
        request_id = new_ref("REQ")
        correlation = f"{case['incident_id']}:{request_id}"
        self.db.execute("""
            INSERT INTO evidence_requests (request_id, incident_id, producer_id, correlation_key, questions, status)
            VALUES (?, ?, ?, ?, ?, 'saved')
        """, (request_id, case["incident_id"], producer_id, correlation, questions))
        return self.advance(case, "producerRequestSaved", {"requestId": request_id}) | {
            "requestId": request_id, "evidenceCorrelationKey": correlation,
        }

    def send_request(self, values, case):
        request = self.db.execute("""
            SELECT r.request_id, r.status, p.contact_address
            FROM evidence_requests r LEFT JOIN a_producer_contacts p USING (producer_id)
            WHERE r.incident_id = ? AND r.request_id = ?
        """, (case["incident_id"], values.get("requestId"))).fetchone()
        if not request:
            raise InvalidDecision("No saved producer request for this incident")
        if request["status"] != "saved":
            status = "answered" if request["status"] == "answered" else "sent"
            return {"incidentRevision": case["revision"], "producerRequestStatus": status}
        if not request["contact_address"]:
            raise InvalidDecision("No producer contact is configured")
        self.db.execute(
            "INSERT INTO producer_outbox (request_id, recipient) VALUES (?, ?)",
            (request["request_id"], request["contact_address"]),
        )
        self.db.execute("UPDATE evidence_requests SET status = 'sent' WHERE request_id = ?", (request["request_id"],))
        return self.advance(case, "producerRequestQueued", {"requestId": request["request_id"]}) | {
            "producerRequestStatus": "sent",
        }

    def save_response(self, values, case):
        response_id = required_text(values, "responseId")
        details = required_text(values, "producerEvidence")
        request_id = required_text(values, "requestId")
        request = self.db.execute("""
            SELECT status FROM evidence_requests WHERE incident_id = ? AND request_id = ?
        """, (case["incident_id"], request_id)).fetchone()
        if not request or request["status"] not in {"sent", "answered"}:
            raise InvalidDecision("Producer reply must match a sent request on the same incident")
        inbox = self.db.execute("SELECT request_id, details FROM producer_inbox WHERE response_id = ?", (response_id,)).fetchone()
        if inbox and tuple(inbox) != (request_id, details):
            raise InvalidDecision("The reply does not match the saved producer message")
        result = {
            "responseId": response_id, "producerRequestStatus": "answered",
            "evidenceReferences": list(dict.fromkeys(string_list(values, "evidenceReferences") + [response_id])),
        }
        evidence = {"requestId": request_id, "details": details}
        existing = self.db.execute("SELECT * FROM case_records WHERE record_id = ?", (response_id,)).fetchone()
        if existing:
            if (existing["incident_id"], existing["kind"], json.loads(existing["data_json"])) != (
                case["incident_id"], "evidence", evidence
            ):
                raise InvalidDecision("The response reference already identifies different evidence")
            return result | {"incidentRevision": case["revision"]}
        self.db.execute("UPDATE evidence_requests SET status = 'answered' WHERE request_id = ?", (request_id,))
        self.db.execute("UPDATE producer_inbox SET recorded_at = CURRENT_TIMESTAMP WHERE response_id = ?", (response_id,))
        return result | self.advance(case, "producerEvidenceSaved", {"responseId": response_id},
                                     records=[(response_id, "evidence", evidence, [])])

    def save_gaps(self, values, case):
        actions = string_list(values, "outstandingActions")
        owner = values.get("producerFollowUpOwner")
        deadline = values.get("producerFollowUpDeadline")
        if owner is not None and not isinstance(owner, str):
            raise InvalidDecision("producerFollowUpOwner must be text")
        if deadline is not None and not isinstance(deadline, str):
            raise InvalidDecision("producerFollowUpDeadline must be text")
        owner = (owner or "").strip() or None
        deadline = (deadline or "").strip() or None
        if (values.get("evidenceGapReason") or values.get("producerRequestStatus") == "failed" or owner or deadline) and "contactProducer" not in actions:
            actions = actions + ["contactProducer"]
        uncertainties = string_list(values, "uncertainties")
        if owner or deadline:
            summary = "Producer follow-up"
            if owner:
                summary += f" owner: {owner}"
            if deadline:
                summary += f" (deadline: {deadline})"
            uncertainties = list(dict.fromkeys(uncertainties + [summary]))
        gaps = {
            "uncertainties": uncertainties, "outstandingActions": actions,
            "reason": values.get("evidenceGapReason"),
            "producerFollowUpOwner": owner, "producerFollowUpDeadline": deadline,
        }
        snapshot = json.loads(case["handover_json"])
        snapshot["uncertainties"] = list(dict.fromkeys(snapshot["uncertainties"] + uncertainties))
        actions = list(dict.fromkeys(snapshot["outstandingActions"] + actions))
        snapshot["outstandingActions"] = actions
        return self.advance(case, "evidenceGapsSaved", gaps, handover=snapshot) | {
            "outstandingActions": actions, "uncertainties": snapshot["uncertainties"],
            "producerFollowUpOwner": owner, "producerFollowUpDeadline": deadline,
        }

    def suspend_listing(self, values, case):
        product_id = required_text(values, "productId")
        approved_by = required_text(values, "approvedBy")
        reason = required_text(values, "restrictionReason")
        staff = self.db.execute("SELECT can_suspend FROM staff WHERE username = ?", (approved_by,)).fetchone()
        if (
            not staff or staff["can_suspend"] != 1
            or values.get("approvedProductId") != product_id
            or values.get("suspensionApproved") is not True
            or values.get("riskFinding") != "confirmed"
            or not self.lookup_producer(values)["producerId"]
        ):
            raise InvalidDecision("A confirmed finding and authorised approval of this exact listing are required")
        reference = new_ref("RESTRICTION")
        producer_id = self.lookup_producer(values)["producerId"]
        self.db.execute("UPDATE products SET sale_status = 'suspended' WHERE product_id = ?", (product_id,))
        snapshot = json.loads(case["handover_json"])
        if snapshot["productId"] == product_id:
            snapshot["saleStatus"] = "suspended"
        record = {"productId": product_id, "producerId": producer_id, "action": "suspended",
                  "approvedBy": approved_by, "reason": reason}
        saved = self.advance(case, "listingSuspended", {"restrictionRef": reference}, handover=snapshot,
                             records=[(reference, "containment", record, [])])
        contact = self.db.execute("SELECT contact_address FROM a_producer_contacts WHERE producer_id = ?",
                                  (producer_id,)).fetchone()
        notice = self.send_message(case["incident_id"], "producerSuspensionNotice", reference, "producer", producer_id, {
            "incidentId": case["incident_id"], "productId": product_id, "restrictionRef": reference,
            "saleStatus": "suspended", "reason": reason,
            "contactAddress": contact["contact_address"] if contact else None,
            "nextStep": "Hold the affected stock. BRFN may ask for batch evidence.",
        })
        return saved | {
            "saleStatus": "suspended", "restrictionEvidence": reference, "restrictionFailed": False,
            "producerNoticeRef": notice,
        }

    def save_assessment(self, values, case):
        risk = values.get("riskFinding")
        if risk not in {"confirmed", "noRisk", "undetermined"}:
            raise InvalidDecision("Choose a valid risk finding")
        findings = required_text(values, "findings")
        uncertainties = string_list(values, "uncertainties")
        actions = string_list(values, "outstandingActions")
        evidence = string_list(values, "evidenceReferences")
        known_evidence = {row["record_id"] for row in self.db.execute(
            "SELECT record_id FROM case_records WHERE incident_id = ? AND kind = 'evidence' AND owner = 'A'",
            (case["incident_id"],),
        )}
        if not set(evidence) <= known_evidence:
            raise InvalidDecision("Assessment references evidence outside this incident")
        product = self.db.execute(
            "SELECT * FROM products WHERE product_id = ?", (values.get("productId"),)
        ).fetchone()
        lookup_status = values.get("orderLookupStatus")
        if lookup_status in {"matched", "noMatches"}:
            trace = self.lookup_orders(values)
            links, lookup_status = trace["orderLinks"], trace["orderLookupStatus"]
        elif lookup_status in {"failed", "notRun"}:
            links = []
        else:
            raise InvalidDecision("Unknown order lookup status")

        previous = json.loads(case["handover_json"] or "{}")
        actions = list(dict.fromkeys(previous.get("outstandingActions", []) + actions))
        requested_work = case["pending_work_ref"]
        completed_work = requested_work if values.get("investigationCompleted") is True else None
        investigation_pending = bool(requested_work and not completed_work)
        if completed_work:
            actions = [action for action in actions if action != "investigation"]
        elif investigation_pending and "investigation" not in actions:
            actions.append("investigation")
        if (lookup_status == "failed" or values.get("failedLookupStage")) and "traceLookup" not in actions:
            actions.append("traceLookup")
        if lookup_status in {"matched", "noMatches"}:
            actions = [action for action in actions if action != "traceLookup"]
        # Recovery tasks add explicit work. Keep it until the staff records its resolution.
        for key, action in (
            ("clarificationReason", "identifyProduct"), ("missingProducerReason", "identifyProducer"),
            ("contactFailureReason", "contactProducer"), ("restrictionFailureReason", "reviewContainment"),
        ):
            if values.get(key) and action not in actions:
                actions.append(action)
        if product:
            actions = [action for action in actions if action not in {"identifyProduct", "identifyProducer"}]
        if values.get("producerRequestStatus") == "answered":
            actions = [action for action in actions if action != "contactProducer"]
        if values.get("restrictionFailed") is True and "reviewContainment" not in actions:
            actions.append("reviewContainment")
        if values.get("restrictionEvidence") and values.get("restrictionFailed") is not True:
            actions = [action for action in actions if action != "reviewContainment"]
        actions = [action for action in actions if action != "earlyNoRiskClosurePolicy"]
        needs_communication = (
            values.get("customerImpactPossible") is True or "customerCommunication" in actions
            or (risk == "confirmed" and not (requested_work or values.get("returnToBRequired")))
        )
        needs_review = (needs_communication or "authorisedReview" in actions
                        or bool(requested_work) or values.get("returnToBRequired") is True)
        early_eligible = (
            risk == "noRisk" and not needs_review and not actions and not uncertainties
            and lookup_status in {"matched", "noMatches"}
            and self.has_evidence(case["incident_id"])
        )
        if early_eligible and self.early_closure_policy == "reviewInB":
            needs_review = True
        if needs_communication and "customerCommunication" not in actions:
            actions.append("customerCommunication")
        if needs_review and "authorisedReview" not in actions:
            actions.append("authorisedReview")
        if early_eligible and self.early_closure_policy == "pending":
            actions.append("earlyNoRiskClosurePolicy")
        mode = "communicationAndReview" if needs_communication else "reviewOnly"
        handover = {
            "productId": product["product_id"] if product else None,
            "producerId": product["producer_id"] if product else None,
            "orderLookupStatus": lookup_status, "orderLinks": links, "riskFinding": risk,
            "findings": findings, "evidenceReferences": evidence, "uncertainties": uncertainties,
            "saleStatus": product["sale_status"] if product else "unknown", "outstandingActions": actions,
            "notificationResultsRef": previous["notificationResultsRef"],
        }
        investigation = {"riskFinding": risk, "findings": findings, "uncertainties": uncertainties,
                         "evidenceReferences": evidence}
        investigation_links = [(ref, "basedOnEvidence") for ref in dict.fromkeys(evidence)]
        if completed_work:
            investigation_links.append((completed_work, "fulfilsWork"))
        records = [(new_ref("INVESTIGATION"), "investigation", investigation, investigation_links)]
        if (
            risk == "confirmed"
            and values.get("suspensionApproved") is False
            and product
            and values.get("approvedProductId") == product["product_id"]
            and isinstance(values.get("restrictionReason"), str)
            and values["restrictionReason"].strip()
            and isinstance(values.get("approvedBy"), str)
            and values["approvedBy"].strip()
        ):
            approved_by = values["approvedBy"].strip()
            staff = self.db.execute("SELECT can_suspend FROM staff WHERE username = ?", (approved_by,)).fetchone()
            if staff and staff["can_suspend"] == 1:
                records.append((new_ref("CONTAINMENT"), "containment", {
                    "productId": product["product_id"],
                    "producerId": product["producer_id"],
                    "action": "notSuspended",
                    "saleStatus": product["sale_status"],
                    "approvedBy": approved_by,
                    "reason": values["restrictionReason"].strip(),
                }, []))
        if lookup_status != "notRun":
            records.append((new_ref("LOOKUP"), "lookup", {
                "productId": handover["productId"], "status": lookup_status, "orderLinks": links,
            }, []))
        saved = self.advance(case, "assessmentSaved", handover, handover=handover, mode=mode, records=records)
        sent_revision = saved["incidentRevision"] if needs_review and not investigation_pending else None
        self.db.execute("""
            UPDATE a_incident_processes SET pending_work_ref = ?, sent_revision = ? WHERE incident_id = ?
        """, (requested_work if investigation_pending else None, sent_revision, case["incident_id"]))
        return saved | {
            "handover": handover, "handoverMode": mode, "reviewRequired": needs_review,
            "communicationRequired": needs_communication, "returnToBRequired": False,
            "investigationPending": investigation_pending,
            "earlyClosureEligible": early_eligible, "earlyNoRiskClosurePolicy": self.early_closure_policy,
        }

    def has_evidence(self, incident_id):
        return self.db.execute("""
            SELECT 1 FROM case_records WHERE incident_id = ? AND owner = 'A'
            AND (kind = 'evidence' OR (kind = 'report' AND length(trim(json_extract(data_json, '$.supportingEvidence'))) > 0))
            LIMIT 1
        """, (incident_id,)).fetchone() is not None

    def can_review(self, username):
        return self.db.execute(
            "SELECT 1 FROM staff WHERE username = ? AND can_review = 1", (username,)
        ).fetchone() is not None

    def save_follow_up(self, values, case):
        ref = required_text(values, "followUpDecisionRef")
        action = required_text(values, "followUpAction")
        reason = required_text(values, "followUpReason")
        owner = required_text(values, "followUpOwner")
        author = required_text(values, "followUpAuthor")
        if action not in {"newInformation", "serviceRecovered", "urgencyChanged", "newInvestigationStep"}:
            raise InvalidDecision("Choose a valid basis for another investigation")
        previous = json.loads(case["handover_json"] or "{}")
        actions = list(dict.fromkeys(previous.get("outstandingActions", []) + string_list(values, "outstandingActions")))
        if self.db.execute("SELECT 1 FROM investigation_decisions WHERE decision_ref = ?", (ref,)).fetchone():
            raise InvalidDecision("Decision reference was already consumed. Record a fresh decision.")
        self.db.execute("""
            INSERT INTO investigation_decisions (decision_ref, incident_id, author, owner, action, reason)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (ref, case["incident_id"], author, owner, action, reason))
        replacement = values.get("updatedProductReference")
        product_reference = replacement.strip() if isinstance(replacement, str) and replacement.strip() else values.get("productReference")
        return self.advance(case, "followUpDecisionSaved", {
            "decisionRef": ref, "outstandingActions": actions, "productReference": product_reference,
        }, handover=previous | {"outstandingActions": actions}) | {
            "lastFollowUpDecisionRef": ref, "outstandingActions": actions, "productReference": product_reference,
        }

    def review_record(self, case, reference):
        incident_id, revision = case["incident_id"], case["revision"]
        row = self.record(incident_id, reference, "reviewDecision", "B", revision)
        if not row:
            return None
        review = json.loads(row["data_json"])
        completion = review.get("operatorCompletion")
        reviewed = review.get("reviewedRevision")
        if (
            review.get("incidentId") != incident_id or review.get("savedRevision") != revision
            or type(reviewed) is not int or reviewed != revision - 1
            or (case["sent_revision"] is not None and reviewed < case["sent_revision"])
            or review.get("reviewerAuthorised") is not True or not self.can_review(review.get("reviewerId"))
            or not isinstance(review.get("reason"), str) or not review["reason"].strip()
            or not isinstance(completion, dict) or completion.get("elementId") != "AuthorisedReview"
            or completion.get("actorId") != review["reviewerId"] or completion.get("incidentId") != incident_id
            or completion.get("incidentRevision") != reviewed
            or not all(isinstance(completion.get(key), str) and completion[key].strip()
                       for key in ("auditLogKey", "processInstanceKey", "elementInstanceKey", "userTaskKey"))
        ):
            return None
        return review

    def work_record(self, case, reference):
        incident_id, revision = case["incident_id"], case["revision"]
        row = self.record(incident_id, reference, "furtherWork", "B", revision)
        if not row:
            return None
        work = json.loads(row["data_json"])
        review_ref = work.get("sourceReviewId")
        action = work.get("action")
        investigation = work.get("investigationActions")
        communication = work.get("communicationActions")
        if (
            action not in ("investigate", "both") or work.get("incidentId") != incident_id
            or work.get("savedRevision") != revision or work.get("reviewerAuthorised") is not True
            or not isinstance(review_ref, str)
            or not self.has_link(incident_id, reference, review_ref, "authorisedBy")
            or not self.has_link(incident_id, review_ref, reference, "requestsWork")
            or not isinstance(investigation, list) or not investigation
            or not isinstance(communication, list) or bool(communication) != (action == "both")
            or work.get("executionOrder") != (["investigation", "communication"] if action == "both" else ["investigation"])
            or any(not isinstance(item, str) or not item.strip() for item in investigation + communication)
        ):
            return None
        review = self.review_record(case, review_ref)
        return work if review and review.get("decision") == action else None

    def retained_notification_scope(self, incident_id, product_id):
        # At closure all work is complete. Use the latest communication request
        # that the reviewer has not superseded.
        row = self.db.execute("""
            SELECT work.* FROM case_records work
            WHERE work.incident_id = ? AND work.owner = 'B' AND work.kind = 'furtherWork'
            AND json_extract(work.data_json, '$.action') IN ('both', 'communication')
            AND NOT EXISTS (
                SELECT 1 FROM case_record_links link
                JOIN case_records later ON later.incident_id = link.incident_id
                    AND later.record_id = link.source_record_id
                JOIN json_each(later.data_json, '$.carriedForwardWorkRefs') carried
                WHERE link.incident_id = work.incident_id AND link.target_record_id = work.record_id
                AND link.relation = 'supersedesWork' AND later.owner = 'B' AND later.kind = 'furtherWork'
                AND later.revision > work.revision AND carried.value = work.record_id
            )
            ORDER BY work.revision DESC, work.record_id DESC LIMIT 1
        """, (incident_id,)).fetchone()
        if not row:
            return set(), set(), set()
        work = json.loads(row["data_json"])
        targets, review_ref = work.get("communicationTargetIds"), work.get("sourceReviewId")
        if (not isinstance(targets, list) or not targets
            or not all(isinstance(target, str) and target.strip() for target in targets)
            or not isinstance(review_ref, str) or work.get("incidentId") != incident_id
            or work.get("savedRevision") != row["revision"] or work.get("reviewerAuthorised") is not True
            or not self.has_link(incident_id, row["record_id"], review_ref, "authorisedBy")
            or not self.has_link(incident_id, review_ref, row["record_id"], "requestsWork")):
            return set(), set(), set()
        review = self.review_record({
            "incident_id": incident_id, "revision": row["revision"], "sent_revision": None,
        }, review_ref)
        if not review or review["decision"] != work["action"]:
            return set(), set(), set()
        refs = review.get("reviewedEvidenceReferences")
        if not isinstance(refs, list) or not all(isinstance(ref, str) for ref in refs):
            return set(), set(), set()

        lookup = self.db.execute("""
            SELECT data_json FROM case_records
            WHERE incident_id = ? AND owner = 'A' AND kind = 'lookup' AND revision < ?
            ORDER BY revision DESC, record_id DESC LIMIT 1
        """, (incident_id, row["revision"])).fetchone()
        baseline = json.loads(lookup["data_json"]) if lookup else {}
        if baseline.get("productId") != product_id or baseline.get("status") != "matched":
            return set(), set(), set()
        order_links = baseline.get("orderLinks")
        if (not isinstance(order_links, list)
            or not all(isinstance(link, dict) and isinstance(link.get("orderId"), str) for link in order_links)):
            return set(), set(), set()
        reviewed_attempts = self.db.execute("""
            SELECT attempt.record_id FROM case_record_links link
            JOIN case_records attempt ON attempt.incident_id = link.incident_id
                AND attempt.record_id = link.target_record_id
            WHERE link.incident_id = ? AND link.source_record_id = ? AND link.relation = 'reviewEvidence'
                AND attempt.owner = 'B' AND attempt.kind = 'notificationAttempt' AND attempt.revision < ?
        """, (incident_id, review_ref, row["revision"]))
        retained_refs = {attempt["record_id"] for attempt in reviewed_attempts} & set(refs)
        return set(targets), {link["orderId"] for link in order_links}, retained_refs

    def communication_recorded(self, case, snapshot):
        incident_id = case["incident_id"]
        actual = self.lookup_orders(snapshot)
        if actual["orderLookupStatus"] != snapshot["orderLookupStatus"] or actual["orderLinks"] != snapshot["orderLinks"]:
            return False
        if snapshot["orderLookupStatus"] == "noMatches":
            return self.db.execute("""
                SELECT 1 FROM case_records r
                JOIN case_record_links l ON l.incident_id = r.incident_id AND l.source_record_id = r.record_id
                WHERE r.incident_id = ? AND r.owner = 'B' AND r.kind = 'notificationResults'
                AND json_extract(r.data_json, '$.assessmentType') = 'zeroRecipients'
                AND json_extract(r.data_json, '$.recipientCount') = 0
                AND l.relation = 'basedOnLookup'
                AND l.target_record_id = (SELECT record_id FROM case_records
                    WHERE incident_id = r.incident_id AND owner = 'A' AND kind = 'lookup'
                    ORDER BY revision DESC, record_id DESC LIMIT 1)
            """, (incident_id,)).fetchone() is not None
        if snapshot["orderLookupStatus"] != "matched" or not snapshot["orderLinks"]:
            return False
        results_ref = snapshot["notificationResultsRef"]
        if not self.record(incident_id, results_ref, "notificationResults", "B"):
            return False

        concern = {key: snapshot[key] for key in ("productId", "riskFinding", "findings")}
        concern.update({key: sorted(set(snapshot[key])) for key in ("evidenceReferences", "uncertainties")})
        concern_key = "CONCERN-" + sha256(encode(concern).encode()).hexdigest()
        orders = self.db.execute("""
            SELECT o.order_id, o.customer_id FROM orders o JOIN order_items i USING (order_id)
            WHERE i.product_id = ? ORDER BY o.order_id
        """, (snapshot["productId"],)).fetchall()
        targets, baseline_orders, retained_refs = self.retained_notification_scope(incident_id, snapshot["productId"])
        attempts = [(r["record_id"], json.loads(r["data_json"])) for r in self.db.execute("""
            SELECT record_id, data_json FROM case_records WHERE incident_id = ? AND owner = 'B'
            AND kind = 'notificationAttempt'
            ORDER BY revision DESC, record_id DESC
        """, (incident_id,))]
        for order in orders:
            may_retain = order["customer_id"] not in targets and order["order_id"] in baseline_orders
            eligible = [
                (ref, attempt) for ref, attempt in attempts
                if attempt.get("concernKey") == concern_key or (may_retain and ref in retained_refs)
            ]
            if not self.order_contact_recorded(incident_id, order, eligible):
                return False
        return True

    def order_contact_recorded(self, incident_id, order, attempts):
        latest = next(((ref, attempt) for ref, attempt in attempts
                       if attempt.get("customerId") == order["customer_id"]
                       and isinstance(attempt.get("orderIds"), list)
                       and order["order_id"] in attempt["orderIds"]), None)
        if latest is None:
            return False
        attempt_ref, attempt = latest
        if attempt.get("status") in ("accepted", "delivered"):
            # A also requires B's authorised confirmation of required work.
            # Acceptance establishes the send only.
            return True
        if attempt.get("status") != "failed":
            return False
        for row in self.db.execute("""
            SELECT r.record_id, r.data_json FROM case_records r JOIN case_record_links l
            ON l.incident_id = r.incident_id AND l.source_record_id = r.record_id
            WHERE r.incident_id = ? AND r.owner = 'B' AND r.kind = 'followUp'
            AND l.relation = 'priorAttempt' AND l.target_record_id = ?
            ORDER BY r.revision DESC, r.record_id DESC
        """, (incident_id, attempt_ref)):
            follow_up = json.loads(row["data_json"])
            if "followUpOutcome" not in follow_up:
                continue
            evidence_ref = follow_up.get("followUpEvidenceRef")
            if (follow_up["followUpOutcome"] != "contactEvidenced"
                or follow_up.get("followUpAction") not in ("manualContact", "alternateContact")
                or follow_up.get("customerId") != order["customer_id"]
                or not self.has_link(incident_id, row["record_id"], evidence_ref, "contactEvidence")):
                return False
            proof = (self.record(incident_id, evidence_ref, "followUp", "B")
                     or self.record(incident_id, evidence_ref, "evidence", "A"))
            if not proof:
                return False
            evidence = json.loads(proof["data_json"])
            return (evidence.get("evidenceType") == "customerContact"
                    and evidence.get("customerId") == order["customer_id"]
                    and evidence.get("concernKey") == attempt.get("concernKey")
                    and isinstance(evidence.get("orderIds"), list) and order["order_id"] in evidence["orderIds"])
        return False

    def verify_b_outcome(self, values, process_key):
        invalid = {"bOutcome": "invalid", "closureVerified": False, "verifiedReviewId": None,
                   "verifiedFurtherWorkRef": None, "verifiedBRevision": None}
        case = self.owned_case(values, process_key)
        sent_revision = values.get("incidentRevision")
        if (not case or case["state"] != "open" or type(sent_revision) is not int
            or case["sent_revision"] != sent_revision or case["revision"] <= sent_revision):
            return invalid
        change = self.db.execute("""
            SELECT 1 FROM case_changes WHERE incident_id = ? AND revision = ?
            AND owner = 'B' AND change_kind = 'saveAuthorisedReview'
        """, (case["incident_id"], case["revision"])).fetchone()
        if not change:
            return invalid
        reference = values.get("correctedBReference")
        review = work = None
        if reference:
            if not isinstance(reference, str) or not self.can_review(values.get("reviewedBy")):
                return invalid
            reference = reference.strip()
            review, work = self.review_record(case, reference), self.work_record(case, reference)
        else:
            result = values.get("bResult")
            revision = values.get("returnedRevision")
            if (not isinstance(result, dict) or result.get("incidentId") != case["incident_id"]
                or type(revision) is not int or revision != case["revision"]):
                return invalid
            action = result.get("action")
            if action == "closed" and isinstance(result.get("authorisedReviewId"), str):
                reference = result["authorisedReviewId"]
                review = self.review_record(case, reference)
            elif action in ("investigate", "both") and isinstance(result.get("furtherWorkRef"), str):
                reference = result["furtherWorkRef"]
                work = self.work_record(case, reference)
                if work and work["action"] != action:
                    return invalid
        if work:
            return invalid | {"bOutcome": work["action"], "verifiedFurtherWorkRef": reference,
                              "verifiedBRevision": case["revision"]}
        snapshot = json.loads(case["handover_json"])
        if (not review or review.get("decision") != "closed" or review.get("requiredActionsComplete") is not True
            or snapshot.get("outstandingActions") != [] or not self.communication_recorded(case, snapshot)):
            return invalid
        self.advance(case, "bClosureVerified", {"authorisedReviewId": reference, "bRevision": case["revision"]},
                     state="closed")
        self.db.execute("UPDATE a_incident_processes SET sent_revision = NULL WHERE incident_id = ?",
                        (case["incident_id"],))
        return invalid | {"bOutcome": "closed", "closureVerified": True, "verifiedReviewId": reference}

    def load_return(self, values, process_key):
        case = self.owned_case(values, process_key)
        if not case or case["state"] != "open":
            raise StaleRevision("The returned incident is no longer open")
        reference = values.get("correctedReloadReference")
        if reference and self.can_review(values.get("reviewedBy")) and case["sent_revision"] is not None:
            reference = required_text(values, "correctedReloadReference")
            corrected = self.verify_b_outcome(values | {"correctedBReference": reference}, process_key) if self.work_record(case, reference) else {}
            work = self.work_record(case, reference) if corrected.get("bOutcome") in {"investigate", "both"} else None
        elif case["revision"] == values.get("verifiedBRevision") and (
            case["sent_revision"] is not None or case["pending_work_ref"] == values.get("verifiedFurtherWorkRef")
        ):
            reference = values.get("verifiedFurtherWorkRef")
            work = self.work_record(case, reference)
        else:
            raise StaleRevision("The returned incident changed. Recheck the saved B decision.")
        if not work:
            raise InvalidDecision("No verified investigation request for this revision")
        self.db.execute("""
            UPDATE a_incident_processes SET pending_work_ref = ?, sent_revision = NULL WHERE incident_id = ?
        """, (reference, case["incident_id"]))
        snapshot = json.loads(case["handover_json"])
        required_actions = ["authorisedReview", "investigation"]
        if work["action"] == "both":
            required_actions.append("customerCommunication")
        actions = list(dict.fromkeys(snapshot["outstandingActions"] + required_actions))
        return snapshot | {
            "incidentId": case["incident_id"], "incidentRevision": case["revision"],
            "handover": snapshot, "handoverMode": case["handover_mode"],
            "requestId": None, "responseId": None, "evidenceCorrelationKey": None,
            "requestNeeded": False, "requestedQuestions": "",
            "producerRequestStatus": "notSent", "handoverNow": False, "waitForProducer": False,
            "customerImpactPossible": work["action"] == "both", "suspensionApproved": False,
            "reviewRequired": True, "communicationRequired": "customerCommunication" in actions,
            "returnToBRequired": True, "outstandingActions": actions,
            "requestedInvestigation": "\n".join(work["investigationActions"]), "investigationCompleted": False,
            "restrictionFailureReason": None, "restrictionFailed": False,
            "contactFailureReason": None, "evidenceGapReason": None,
            "correctedBReference": None, "correctedReloadReference": None,
        }

    def early_review(self, values, case):
        snapshot = json.loads(case["handover_json"] or "{}")
        if (self.early_closure_policy != "reviewInA" or case["state"] != "open" or snapshot["riskFinding"] != "noRisk"
            or values.get("earlyReviewDecision") != "close" or not self.can_review(values.get("reviewedBy"))
            or snapshot.get("outstandingActions") != [] or snapshot.get("uncertainties") != []
            or not self.has_evidence(case["incident_id"]) or not str(values.get("earlyReviewReason") or "").strip()):
            return {"earlyClosureStatus": "open", "earlyReviewId": None, "incidentRevision": case["revision"]}
        reason = required_text(values, "earlyReviewReason")
        review = new_ref("REVIEW")
        return self.advance(case, "earlyClosureVerified", {
            "authorisedReviewId": review, "reviewerId": values["reviewedBy"], "reason": reason,
        }, state="closed") | {
            "earlyClosureStatus": "closed", "earlyReviewId": review,
        }
