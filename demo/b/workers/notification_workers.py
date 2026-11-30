"""Persist prepared requests, durable send outcomes and attributable follow-up."""

import re
from datetime import datetime

from case_data import canonical_json, parse_handover_input
from communication_data import reference
from communication_history import communication_actions
from communication_policy import CONTACT_REQUIRED
from communication_workers import assessment, build_plan, current
from notification_adapter import NotificationError, nonblank
from notification_policy import parse_demo_policy
from storage import StaleRevisionError


class WorkerCheck(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def ensure(condition, code, message):
    if not condition:
        raise WorkerCheck(code, message)


def equal(a, b):
    return canonical_json(a) == canonical_json(b)


def context(queue, results_ref, work_ref):
    first = queue[0]
    return dict(
        recipientRef=first["customerId"],
        priorAttemptRef=first["priorAttemptRef"],
        priorFailureReason=first["reason"],
        followUpOutstanding="Record observed work. Unresolved contact remains outstanding; acceptance is not contact evidence.",
        priorResultsRef=results_ref,
        queue=queue,
        workRef=work_ref,
    )


def recovery(error, progress):
    result = dict(
        route="recover",
        diagnosticCode=(
            "staleRevision" if isinstance(error, StaleRevisionError) else "notificationOrHistoryFailure"
        ),
        diagnosticMessage="Reload and reconcile the saved case before continuing.",
    )
    if isinstance(error, (NotificationError, WorkerCheck)):
        result.update(diagnosticCode=error.code, diagnosticMessage=str(error))
    if progress is not None:
        result["savedRevision"] = progress
    return result


def attempt_ref(operation):
    return reference("ATTEMPT", dict(operationId=operation))


def record_ref(operation):
    return reference("RECORD-ATTEMPT", dict(operationId=operation))


def valid_timestamp(value):
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        return True
    except (ValueError, TypeError, AttributeError):
        return False


class NotificationWorkers:
    def __init__(self, store, adapter, policy, controls=None):
        self.store, self.adapter = store, adapter
        self.policy, self.controls = parse_demo_policy(policy), controls or {}

    def _operator(self, caller, evidence, element_id, submission):
        ensure(
            isinstance(evidence, dict)
            and evidence.get("elementId") == element_id
            and evidence.get("incidentId") == caller["incidentId"]
            and equal(evidence.get("incidentRevision"), caller["incidentRevision"])
            and equal(evidence.get("submission"), submission),
            "operatorContextMismatch",
            "The current native task submission and case revision must match.",
        )
        ensure(
            evidence.get("actorId") in self.policy["operatorIds"]
            and re.fullmatch(r"[0-9]+-[0-9]+", str(evidence.get("auditLogKey")))
            and valid_timestamp(evidence.get("timestamp"))
            and all(
                re.fullmatch(r"[0-9]+", str(evidence.get(k)))
                for k in ("processInstanceKey", "elementInstanceKey", "userTaskKey")
            ),
            "operatorNotPermitted",
            "The authenticated completing operator is not enabled by the local rehearsal policy.",
        )

    def _progress(self, caller, allowed):
        saved = current(self.store, caller, True)
        rev = caller["incidentRevision"]
        ensure(
            saved["incident"]["incidentRevision"] >= rev
            and all(c["operationId"] in allowed for c in self.store.changes_since(caller["incidentId"], rev)),
            "staleRevision",
            "Other case work intervened. Reload and prepare again.",
        )
        return saved

    def _freeze(self, caller, saved, criteria, plan, draft, completion, batch_ref):
        ensure(
            saved["incident"]["incidentRevision"] == caller["incidentRevision"],
            "staleRevision",
            "The case changed before the request was frozen.",
        )
        fresh = build_plan(saved, self.policy["contactCompletion"])
        ensure(
            fresh["route"] == "prepare"
            and equal(fresh["targets"], plan.get("targets"))
            and fresh["messageOperationRef"] == plan.get("messageOperationRef"),
            "invalidPlan",
            "Targets differ from the saved assessment.",
        )
        h = saved["incident"]["handover"]
        requests = []
        for target in fresh["targets"]:
            orders = [l["orderId"] for l in target["orderLinks"]]
            matches = [
                o
                for o in saved["orders"]
                if o["orderId"] in orders and o["customerId"] == target["customerId"]
            ]
            ensure(
                matches
                and len(matches) == len(orders)
                and all(o["email"] == matches[0]["email"] for o in matches),
                "destinationMismatch",
                "Resolve one saved destination per affected customer.",
            )
            destination = matches[0]["email"]
            ensure(
                re.fullmatch(r"[^\s@]+@brfn\.example", destination),
                "destinationMismatch",
                "Only fictional brfn.example contacts are enabled.",
            )
            version = criteria["concernKey"]
            if "workRequestRef" in criteria:
                version = reference(
                    "MESSAGE-VERSION", {k: criteria[k] for k in ("concernKey", "workRequestRef")}
                )
            description = "confirmed" if h["riskFinding"] == "confirmed" else "possible"
            message = dict(
                version=version,
                purpose="incidentConcern",
                subject=f"Fictional demo: {description} product concern",
                body=f"Local simulation only. Product {criteria['productId']}; concern {h['riskFinding']}. Orders: {', '.join(orders)}. {draft['messageSummary']}",
            )
            requests.append(
                dict(
                    operationId=target["operationId"],
                    incidentId=caller["incidentId"],
                    customerId=target["customerId"],
                    orderIds=orders,
                    intendedAttempt=1,
                    channel="email",
                    destination=destination,
                    message=message,
                )
            )
        change = self.store.save_change(
            dict(
                incidentId=caller["incidentId"],
                expectedRevision=caller["incidentRevision"],
                operationId=reference("RESERVE-SEND", dict(batchRef=batch_ref)),
                owner="B",
                changeKind="freezeNotificationRequests",
                handover={**h, "notificationResultsRef": batch_ref},
                records=[
                    dict(
                        recordId=batch_ref,
                        kind="notificationResults",
                        data=dict(
                            stage="pendingSend",
                            criteria=criteria,
                            draft=draft,
                            requests=requests,
                            messageOperationRef=plan["messageOperationRef"],
                            operatorCompletion=completion,
                            policy=self.policy,
                        ),
                    )
                ],
            )
        )
        return change["savedRevision"]

    def send(self, value, completion):
        progress = None
        try:
            caller = parse_handover_input(value)
            plan, draft = value.get("bPlan"), value.get("bMessageDraft")
            ensure(
                isinstance(plan, dict) and isinstance(draft, dict),
                "invalidSubmission",
                "Required worker data is missing.",
            )
            self._operator(caller, completion, "PrepareCommunication", draft)
            ensure(
                nonblank(draft.get("messageSummary"))
                and set(draft) == {"messageSummary", "notificationChannel"}
                and draft["notificationChannel"] == "email",
                "invalidDraft",
                "Supply the prepared message and fictional email channel.",
            )
            incident, rev = caller["incidentId"], caller["incidentRevision"]
            ensure(
                plan.get("route") == "prepare"
                and plan.get("incidentId") == incident
                and plan.get("assessedRevision") == rev,
                "invalidPlan",
                "The prepared plan must match this case and revision.",
            )
            ensure(
                not self.adapter.unresolved(incident),
                "acceptanceUnknown",
                "Reconcile earlier unknown simulated acceptance first.",
            )
            snapshot = current(self.store, caller, True)
            criteria = assessment(snapshot)["criteria"]
            ensure(
                equal(criteria, plan.get("criteria")),
                "stalePlan",
                "Investigation or lookup criteria changed during preparation.",
            )
            finding = snapshot["incident"]["handover"]["riskFinding"]
            if finding == "undetermined":
                text = re.sub(
                    r"\b(?:not(?:\s+yet)?|never)\s+confirmed\b", "", draft["messageSummary"], flags=re.I
                )
                ensure(
                    not re.search(r"\bconfirmed\b", text, re.I),
                    "invalidDraft",
                    "An undetermined concern must not be described as confirmed.",
                )
            ensure(
                finding != "noRisk",
                "clearedFindingPolicyRequired",
                "A cleared finding requires a policy decision.",
            )
            records = snapshot["records"]
            batches = [
                r
                for r in records
                if r["kind"] == "notificationResults"
                and r["data"].get("stage") == "pendingSend"
                and equal(r["data"].get("criteria"), criteria)
                and not any(
                    f["data"].get("stage") == "sendComplete" and f["data"].get("batchRef") == r["recordId"]
                    for f in records
                )
            ]
            ensure(
                len(batches) <= 1,
                "ambiguousBatch",
                "More than one pending message batch requires reconciliation.",
            )
            planned = reference("SEND-BATCH", {"messageOperationRef": plan.get("messageOperationRef")})
            batch = (
                batches[0]
                if batches
                else next(
                    (
                        r
                        for r in records
                        if r["recordId"] == planned and r["data"].get("stage") == "pendingSend"
                    ),
                    None,
                )
            )
            if not batch:
                progress = self._freeze(caller, snapshot, criteria, plan, draft, completion, planned)
                batch = next(r for r in self.store.list_records(incident) if r["recordId"] == planned)
            data, batch_ref = batch["data"], batch["recordId"]
            ensure(
                equal(data["draft"], draft)
                and equal(data["criteria"], criteria)
                and equal(data["policy"], self.policy),
                "operationConflict",
                "A frozen message or its completion policy cannot be edited under the same operations.",
            )
            requests = data["requests"]
            ensure(isinstance(requests, list) and requests, "invalidBatch", "The frozen batch is incomplete.")
            identity = dict(batchRef=batch_ref)
            final_ref, final_op = reference("SEND-RESULTS", identity), reference("COMPLETE-SEND", identity)
            allowed = {
                reference("RESERVE-SEND", identity),
                final_op,
                *(record_ref(r["operationId"]) for r in requests),
            }
            latest = self._progress(caller, allowed)
            progress = latest["incident"]["incidentRevision"]
            final = next((r for r in latest["records"] if r["recordId"] == final_ref), None)
            if final:
                ensure(
                    final["revision"] == progress
                    and final["data"]["operatorCompletion"]["userTaskKey"] == completion["userTaskKey"],
                    "staleRevision",
                    "The earlier send cannot represent a later revision or new preparation.",
                )
                return {"bSend": final["data"]["workerResult"]}
            for request in requests:
                latest = self._progress(caller, allowed)
                op = request["operationId"]
                existing = next((r for r in latest["records"] if r["recordId"] == attempt_ref(op)), None)
                if existing:
                    ensure(
                        existing["kind"] == "notificationAttempt"
                        and existing["data"].get("operationId") == op
                        and equal(existing["data"].get("request"), request),
                        "operationConflict",
                        "The saved attempt differs from its frozen request.",
                    )
                    continue
                ensure(
                    equal(assessment(latest)["criteria"], criteria)
                    and all(
                        any(
                            o["orderId"] == i
                            and o["customerId"] == request["customerId"]
                            and o["email"] == request["destination"]
                            for o in latest["orders"]
                        )
                        for i in request["orderIds"]
                    ),
                    "stalePlan",
                    "Saved recipient data changed. Reconcile before sending.",
                )
                terminal = self.adapter.invoke(request, self.controls.get(request["customerId"], "accepted"))
                attempt_data = dict(
                    **terminal,
                    status=terminal["outcome"],
                    customerId=request["customerId"],
                    orderIds=request["orderIds"],
                    concernKey=criteria["concernKey"],
                    channel=request["channel"],
                    purpose=request["message"]["purpose"],
                    messageVersion=request["message"]["version"],
                    intendedAttempt=request["intendedAttempt"],
                    attemptedAt=terminal["timestamp"],
                    request=request,
                    operatorCompletion=completion,
                )
                change = self.store.save_change(
                    dict(
                        incidentId=incident,
                        expectedRevision=latest["incident"]["incidentRevision"],
                        operationId=record_ref(op),
                        owner="B",
                        changeKind="recordNotificationAttempt",
                        records=[
                            dict(
                                recordId=attempt_ref(op),
                                kind="notificationAttempt",
                                data=attempt_data,
                                links=[dict(targetRecordId=batch_ref, relation="notificationResults")],
                            )
                        ],
                    )
                )
                progress = change["savedRevision"]
            latest = self._progress(caller, allowed)
            assessed = build_plan(latest, self.policy["contactCompletion"])
            queue = assessed["followUpTargets"]
            result = dict(
                route="followUp" if queue else "review",
                savedRevision=latest["incident"]["incidentRevision"] + 1,
                resultsRef=final_ref,
            )
            if queue:
                result["followUpContext"] = context(queue, final_ref, final_ref)
            h = latest["incident"]["handover"]
            actions = communication_actions(
                h["outstandingActions"],
                assessed["communicationComplete"],
                bool(queue),
                self.policy["contactCompletion"] == CONTACT_REQUIRED,
            )
            data = dict(
                stage="sendComplete",
                policy=self.policy,
                batchRef=batch_ref,
                followUpQueue=queue,
                workerResult=result,
                operatorCompletion=completion,
            )
            if "workRequestRef" in criteria:
                data["workRequestRef"] = criteria["workRequestRef"]
            self.store.save_change(
                dict(
                    incidentId=incident,
                    expectedRevision=latest["incident"]["incidentRevision"],
                    operationId=final_op,
                    owner="B",
                    changeKind="completeNotificationBatch",
                    handover={**h, "notificationResultsRef": final_ref, "outstandingActions": actions},
                    records=[
                        dict(
                            recordId=final_ref,
                            kind="notificationResults",
                            data=data,
                            links=[
                                dict(targetRecordId=attempt_ref(r["operationId"]), relation="attempt")
                                for r in requests
                            ],
                        )
                    ],
                )
            )
            return {"bSend": result}
        except Exception as error:
            return {"bSend": recovery(error, progress)}

    def follow_up(self, value, completion):
        progress = None
        try:
            caller = parse_handover_input(value)
            submission, c = value.get("bFollowUpSubmission"), value.get("bFollowUpContext")
            ensure(
                isinstance(submission, dict) and isinstance(c, dict),
                "invalidSubmission",
                "Required worker data is missing.",
            )
            self._operator(caller, completion, "FollowUpContact", submission)
            work_ref, customer, prior = c.get("workRef"), c.get("recipientRef"), c.get("priorAttemptRef")
            ensure(
                nonblank(work_ref)
                and isinstance(customer, str)
                and customer == completion.get("recipientRef")
                and prior == completion.get("priorAttemptRef"),
                "operatorContextMismatch",
                "Follow-up must match the completed task recipient and prior attempt.",
            )
            action, outcome, evidence_ref = (
                submission.get("followUpAction"),
                submission.get("followUpOutcome"),
                submission.get("followUpEvidenceRef"),
            )
            evidenced = outcome == "contactEvidenced"
            ensure(
                set(submission)
                == {"followUpAction", "followUpEvidenceRef", "followUpOutcome", "followUpReason"}
                and action in ("alternateContact", "manualContact", "escalate")
                and outcome in ("contactEvidenced", "noContact", "pending")
                and nonblank(submission["followUpReason"])
                and not (action == "escalate" and evidenced)
                and (nonblank(evidence_ref) if evidenced else evidence_ref is None),
                "invalidFollowUp",
                "Invalid follow-up action, outcome or evidence.",
            )
            incident, revision = caller["incidentId"], caller["incidentRevision"]
            op = reference(
                "FOLLOWUP-OP",
                dict(
                    incidentId=incident,
                    workRef=work_ref,
                    priorAttemptRef=prior,
                    userTaskKey=completion["userTaskKey"],
                ),
            )
            ref = reference("FOLLOWUP", dict(operationId=op))
            saved = self._progress(caller, {op})
            progress = saved["incident"]["incidentRevision"]
            by_id = {r["recordId"]: r for r in saved["records"]}
            if ref in by_id:
                replay = by_id[ref]
                ensure(
                    equal(replay["data"]["submission"], submission) and replay["revision"] == progress,
                    "operationConflict",
                    "Previous follow-up differs or later work exists.",
                )
                return {"bFollowUp": replay["data"]["workerResult"]}
            ensure(
                progress == revision, "staleRevision", "The case changed while follow-up was being recorded."
            )
            attempt = by_id.get(prior)
            ensure(
                attempt
                and attempt["kind"] == "notificationAttempt"
                and attempt["data"].get("customerId") == customer,
                "invalidFollowUp",
                "The prior attempt must belong to this incident and customer.",
            )
            work = by_id.get(work_ref)
            if work and work["kind"] != "notificationResults":
                work = None
            queue = (
                work["data"].get("followUpQueue")
                if work
                else build_plan(saved, self.policy["contactCompletion"])["followUpTargets"]
            )
            ensure(isinstance(queue, list), "invalidFollowUp", "Saved follow-up queue missing.")
            criteria = assessment(saved)["criteria"]
            if not work:
                identity = dict(incidentId=incident, concernKey=criteria["concernKey"], followUpTargets=queue)
                if "workRequestRef" in criteria:
                    identity["workRequestRef"] = criteria["workRequestRef"]
                ensure(
                    reference("FOLLOWUP-WORK", identity) == work_ref,
                    "invalidFollowUp",
                    "Unrecognized assessment follow-up queue.",
                )
            handled = {
                r["data"].get("priorAttemptRef")
                for r in saved["records"]
                if r["kind"] == "followUp" and r["data"].get("workRef") == work_ref
            }
            remaining = [item for item in queue if item["priorAttemptRef"] not in handled]
            ensure(
                remaining
                and equal(remaining, c.get("queue"))
                and remaining[0]["priorAttemptRef"] == prior
                and remaining[0]["customerId"] == customer,
                "staleFollowUpQueue",
                "Follow-up queue changed or already advanced.",
            )
            if evidenced:
                evidence = by_id.get(evidence_ref)
                ensure(
                    evidence
                    and evidence["kind"] in ("evidence", "followUp")
                    and evidence["data"].get("evidenceType") == "customerContact"
                    and evidence["data"].get("customerId") == customer
                    and evidence["data"].get("concernKey") == attempt["data"]["concernKey"]
                    and isinstance(evidence["data"].get("orderIds"), list)
                    and set(attempt["data"]["orderIds"]) <= set(evidence["data"]["orderIds"]),
                    "contactEvidenceMissing",
                    "Evidence must cover this customer, attempt and concern.",
                )
            next_queue, results_ref = remaining[1:], reference("FOLLOWUP-RESULTS", dict(operationId=op))
            result = dict(
                route="more" if next_queue else "review", savedRevision=revision + 1, resultsRef=results_ref
            )
            if next_queue:
                result["followUpContext"] = context(next_queue, results_ref, work_ref)
            records = (
                []
                if work
                else [
                    dict(
                        recordId=work_ref,
                        kind="notificationResults",
                        data=dict(stage="followUpQueue", followUpQueue=queue),
                    )
                ]
            )
            links = [
                dict(targetRecordId=prior, relation="priorAttempt"),
                dict(targetRecordId=work_ref, relation="work"),
            ]
            if evidenced:
                links.append(dict(targetRecordId=evidence_ref, relation="contactEvidence"))
            records.append(
                dict(
                    recordId=ref,
                    kind="followUp",
                    data=dict(
                        **submission,
                        submission=submission,
                        customerId=customer,
                        priorAttemptRef=prior,
                        workRef=work_ref,
                        operatorCompletion=completion,
                        workerResult=result,
                        simulated=True,
                    ),
                    links=links,
                )
            )
            records.append(
                dict(
                    recordId=results_ref,
                    kind="notificationResults",
                    data=dict(
                        stage="followUpResult",
                        policy=self.policy,
                        followUpQueue=queue,
                        workRef=work_ref,
                        followUpRef=ref,
                    ),
                    links=[
                        dict(targetRecordId=r["recordId"], relation="attempt")
                        for r in saved["records"]
                        if r["kind"] == "notificationAttempt"
                    ],
                )
            )
            projected = {
                **saved,
                "records": [
                    *saved["records"],
                    *({**r, "incidentId": incident, "revision": revision + 1, "owner": "B"} for r in records),
                ],
                "links": [
                    *saved["links"],
                    *({**l, "sourceRecordId": r["recordId"]} for r in records for l in r.get("links", [])),
                ],
            }
            complete = build_plan(projected, self.policy["contactCompletion"])["communicationComplete"]
            if complete and "workRequestRef" in criteria:
                records[-1]["data"]["completedWorkRef"] = criteria["workRequestRef"]
            h = saved["incident"]["handover"]
            actions = (
                [
                    a
                    for a in h["outstandingActions"]
                    if a not in ("customerCommunication", "followUp", "contactCompletionPolicy")
                ]
                if complete
                else list(dict.fromkeys([*h["outstandingActions"], "customerCommunication", "followUp"]))
            )
            self.store.save_change(
                dict(
                    incidentId=incident,
                    expectedRevision=revision,
                    operationId=op,
                    owner="B",
                    changeKind="recordOperatorFollowUp",
                    handover={**h, "notificationResultsRef": results_ref, "outstandingActions": actions},
                    records=records,
                )
            )
            return {"bFollowUp": result}
        except Exception as error:
            return {"bFollowUp": recovery(error, progress)}
