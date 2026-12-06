"""Load the saved case, assess the purchase set and plan outstanding contact work."""

from case_data import parse_handover_input
from communication_data import concern_key, order_links, reference
from communication_history import attempt_for_work, contact_for, recipient_history, repeat_scope
from communication_policy import CONTACT_REQUIRED
from further_work import active_communication_work, investigation_fulfilled, linked
from storage import StaleRevisionError


class CheckFailure(ValueError):
    def __init__(self, code, message, status="failed"):
        self.code, self.status = code, status
        super().__init__(message)


def check(condition, code, message):
    if not condition:
        raise CheckFailure(code, message)


def failure(error):
    if isinstance(error, CheckFailure):
        return dict(diagnosticCode=error.code, diagnosticMessage=str(error))
    if isinstance(error, StaleRevisionError):
        return dict(
            diagnosticCode="staleRevision", diagnosticMessage="Reload the saved case before continuing."
        )
    return dict(
        diagnosticCode="storageOrHistoryFailure",
        diagnosticMessage="The case or history could not be validated.",
    )


def caller_input(value):
    try:
        return parse_handover_input(value)
    except (ValueError, TypeError, KeyError) as exc:
        raise CheckFailure(
            "invalidCallerInput",
            "The four caller variables do not match the handover contract.",
            "invalidInput",
        ) from exc


def zero_criteria_match(actual, wanted):
    if not isinstance(actual, dict) or not isinstance(wanted, dict):
        return False
    return {k: v for k, v in actual.items() if k != "workRequestRef" or k in wanted} == wanted


def current(store, caller, allow_replay=False):
    saved = store.read_case(caller["incidentId"])
    if not saved:
        raise CheckFailure(
            "incidentNotFound", "The incident does not exist in the shared store.", "missingIncident"
        )
    incident = saved["incident"]
    if not allow_replay and incident["incidentRevision"] != caller["incidentRevision"]:
        raise CheckFailure("staleRevision", "The caller revision differs from the saved incident.", "stale")
    check(incident["state"] == "open", "caseClosed", "The saved incident is already closed.")
    h, supplied = incident["handover"], caller["handover"]
    for key in (
        "productId",
        "producerId",
        "riskFinding",
        "findings",
        "saleStatus",
        "orderLookupStatus",
        "evidenceReferences",
    ):
        check(supplied[key] == h[key], "snapshotMismatch", f"The caller {key} differs from the saved case.")
    try:
        same_links = order_links(supplied["orderLinks"]) == order_links(h["orderLinks"])
    except ValueError as error:
        raise CheckFailure("conflictingOrderLinks", "Duplicate order links disagree.") from error
    check(same_links, "snapshotMismatch", "Caller order links differ from the saved case.")
    records = saved["records"]
    for ref in (supplied["notificationResultsRef"], h["notificationResultsRef"]):
        if ref is None:
            continue
        result = next(
            (r for r in records if r["recordId"] == ref and r["kind"] == "notificationResults"), None
        )
        check(result, "missingPriorResults", "Referenced notification results are missing for this incident.")
        check(
            result["data"].get("assessmentType") == "zeroRecipients"
            or result["data"].get("stage") == "pendingSend"
            or any(
                r["kind"] == "notificationAttempt"
                and (
                    linked(saved, r["recordId"], ref, "notificationResults")
                    or linked(saved, ref, r["recordId"], "attempt")
                )
                for r in records
            ),
            "missingPriorAttempts",
            "A prior results reference has no saved attempt history.",
        )
    for ref in h["evidenceReferences"]:
        check(
            any(r["recordId"] == ref and r["kind"] in ("evidence", "investigation") for r in records),
            "missingEvidence",
            "Investigation evidence cannot be resolved for this incident.",
        )
    return saved


def assessment(snapshot):
    h, product = snapshot["incident"]["handover"], snapshot["product"]
    check(
        product and product["producerId"] == h["producerId"],
        "productUnavailable",
        "Resolve the affected product and producer.",
    )
    check(
        product["saleStatus"] == h["saleStatus"],
        "listingMismatch",
        "The sale status differs from the actual listing.",
    )
    status = h["orderLookupStatus"]
    check(
        status in ("matched", "noMatches"),
        "lookupNotRun" if status == "notRun" else "lookupFailed",
        "A completed lookup is required before communication.",
    )
    lookup = next((r for r in reversed(snapshot["records"]) if r["kind"] == "lookup"), None)
    check(
        lookup
        and lookup["data"].get("productId") == h["productId"]
        and lookup["data"].get("status") == status,
        "lookupEvidenceMissing",
        "A matching saved completed lookup is required.",
    )
    links = order_links(h["orderLinks"])
    check(
        order_links(lookup["data"]["orderLinks"]) == links,
        "lookupEvidenceMismatch",
        "Lookup evidence and handover links disagree.",
    )
    orders = snapshot["orders"]
    check(
        all(o["fulfilmentStatus"] == "fulfilled" for o in orders),
        "eligibilityPolicyRequired",
        "Other fulfilment states need an eligibility decision.",
    )
    check(
        order_links(orders) == links,
        "purchaseMismatch",
        "Handover links differ from the affected product purchases.",
    )
    check(
        (status == "noMatches") == (len(orders) == 0),
        "lookupStatusMismatch",
        "Lookup status contradicts the purchase set.",
    )
    groups = {}
    for order in orders:
        check(
            isinstance(order.get("email"), str) and order["email"].strip(),
            "destinationUnavailable",
            "An affected customer needs a usable contact destination.",
        )
        groups.setdefault(order["customerId"], []).append(
            {k: order[k] for k in ("orderId", "fulfilmentStatus")}
        )
    work = active_communication_work(snapshot)
    check(
        not work or work["data"]["action"] != "both" or investigation_fulfilled(snapshot, work),
        "investigationFirstRequired",
        "A must fulfil the linked investigation before combined communication resumes.",
    )
    criteria = dict(
        productId=product["productId"],
        producerId=product["producerId"],
        lookupStatus=status,
        eligibilityPolicy="fulfilled-demo-v1",
        lookupEvidenceRef=lookup["recordId"],
        concernKey=concern_key(h),
    )
    if work:
        criteria["workRequestRef"] = work["recordId"]
    return dict(
        criteria=criteria, recipients=[dict(customerId=k, orderLinks=groups[k]) for k in sorted(groups)]
    )


def _check_attempts(snapshot, attempts, recipients, key):
    seen = set()
    for attempt in attempts:
        data = attempt["data"]
        op = data.get("operationId")
        check(
            isinstance(op, str) and op.strip() and op not in seen,
            "invalidAttemptHistory",
            "Attempt operation identities are missing or duplicated.",
        )
        seen.add(op)
        ids = data.get("orderIds")
        check(
            all(isinstance(data.get(k), str) and data[k].strip() for k in ("concernKey", "customerId"))
            and isinstance(ids, list)
            and ids
            and all(isinstance(i, str) and i.strip() for i in ids)
            and data.get("status") in ("accepted", "failed", "pending", "unknown"),
            "invalidAttemptHistory",
            "Attempt scope or outcome needs reconciliation.",
        )
        check(
            data["status"] not in ("pending", "unknown"),
            "acceptanceUnresolved",
            "Reconcile uncertain prior acceptance before another send.",
        )
        check(
            any(
                r["kind"] == "notificationResults"
                and linked(snapshot, attempt["recordId"], r["recordId"], "notificationResults")
                for r in snapshot["records"]
            ),
            "missingPriorResults",
            "A saved attempt is missing its results record.",
        )
        if data["concernKey"] == key:
            check(
                any(
                    r["customerId"] == data["customerId"]
                    and set(ids) <= {l["orderId"] for l in r["orderLinks"]}
                    for r in recipients
                ),
                "invalidAttemptOrders",
                "Attempt orders do not belong to the affected customer.",
            )


def build_plan(snapshot, completion_rule=CONTACT_REQUIRED):
    assessed = assessment(snapshot)
    criteria, recipients = assessed["criteria"], assessed["recipients"]
    work, scope = active_communication_work(snapshot), repeat_scope(snapshot)
    incident = snapshot["incident"]
    h, key = incident["handover"], criteria["concernKey"]
    attempts = [r for r in snapshot["records"] if r["kind"] == "notificationAttempt"]
    _check_attempts(snapshot, attempts, recipients, key)
    targets, queue, accepted = [], [], []
    work_ref = {"workRequestRef": work["recordId"]} if work else {}
    for recipient in recipients:
        customer = recipient["customerId"]
        history = recipient_history(snapshot, customer, key)
        latest = {}
        for attempt in history:
            for order_id in attempt["data"]["orderIds"]:
                check(
                    order_id in {o["orderId"] for o in recipient["orderLinks"]},
                    "invalidAttemptOrders",
                    "Prior orders do not belong to this customer.",
                )
                previous = latest.get(order_id)
                check(
                    not previous or previous["revision"] != attempt["revision"],
                    "ambiguousAttemptHistory",
                    "Overlapping attempts at the same revision need reconciliation.",
                )
                latest[order_id] = attempt
        if not scope or customer in scope["targetIds"]:
            covered = set(latest)
            if work and scope and scope["work"]["recordId"] == work["recordId"]:
                covered = {
                    i for a in history if attempt_for_work(snapshot, a, work) for i in a["data"]["orderIds"]
                }
            pending = [l for l in recipient["orderLinks"] if l["orderId"] not in covered]
            if pending:
                operation = reference(
                    "NOTIFY-OP",
                    dict(
                        incidentId=incident["incidentId"],
                        customerId=customer,
                        concernKey=key,
                        orderIds=sorted(l["orderId"] for l in pending),
                        purpose="incidentConcern",
                        channel="email",
                        intendedAttempt=1,
                        **work_ref,
                    ),
                )
                targets.append(dict(customerId=customer, orderLinks=pending, operationId=operation))
        for ref in dict.fromkeys(a["recordId"] for a in latest.values()):
            ids = [i for i, a in latest.items() if a["recordId"] == ref]
            attempt = latest[ids[0]]
            if all(contact_for(snapshot, attempt, i) for i in ids):
                continue
            if attempt["data"]["status"] == "accepted" and customer not in accepted:
                accepted.append(customer)
            if attempt["data"]["status"] == "failed" or any(
                r["kind"] == "followUp" and linked(snapshot, r["recordId"], ref, "priorAttempt")
                for r in snapshot["records"]
            ):
                reason = attempt["data"].get("reason")
                queue.append(
                    dict(
                        customerId=customer,
                        priorAttemptRef=ref,
                        orderIds=ids,
                        reason=(
                            reason
                            if isinstance(reason, str)
                            else "Contact is unresolved; prior outcome is retained."
                        ),
                    )
                )
    if completion_rule != CONTACT_REQUIRED:
        for attempt in attempts:
            data = attempt["data"]
            if data["status"] != "failed" or any(t["priorAttemptRef"] == attempt["recordId"] for t in queue):
                continue
            orders = {
                l["orderId"]
                for r in recipients
                if r["customerId"] == data["customerId"]
                for l in r["orderLinks"]
            }
            ids = [i for i in data["orderIds"] if i in orders]
            if any(not contact_for(snapshot, attempt, i) for i in ids):
                queue.append(
                    dict(
                        customerId=data["customerId"],
                        priorAttemptRef=attempt["recordId"],
                        reason="Earlier failed sending still has unresolved follow-up.",
                        orderIds=ids,
                    )
                )
    plan = dict(
        route="review",
        incidentId=incident["incidentId"],
        assessedRevision=incident["incidentRevision"],
        concernKey=key,
        **assessed,
        targets=targets,
        followUpTargets=queue,
        priorResultsRef=h["notificationResultsRef"],
        pendingWork=list(h["outstandingActions"]),
        communicationChecked=False,
        communicationComplete=False,
        acceptedWithoutContact=accepted,
        **work_ref,
    )
    extra = []
    if scope:
        for r in recipients:
            customer = r["customerId"]
            orders = [l["orderId"] for l in r["orderLinks"]]
            retained = {
                i
                for a in attempts
                if a["data"]["customerId"] == customer and a["recordId"] in scope["retainedAttemptRefs"]
                for i in a["data"]["orderIds"]
            }
            excluded = customer not in scope["targetIds"] and not set(orders) <= retained
            extra.extend((customer, i) for i in orders if excluded or i not in scope["orderIds"])
    if extra:
        plan.update(
            targets=[],
            communicationChecked=True,
            scopeDecisionRequired=dict(
                customerIds=sorted({c for c, _ in extra}), orderIds=sorted({i for _, i in extra})
            ),
        )
        plan["pendingWork"] = list(dict.fromkeys([*plan["pendingWork"], "recipientScopeDecision"]))
    elif not recipients:
        identity = dict(incidentId=incident["incidentId"], criteria=criteria)
        plan.update(zeroOperationId=reference("ZERO-OP", identity), zeroRecordId=reference("ZERO", identity))
        previous = next(
            (
                r
                for r in snapshot["records"]
                if r["kind"] == "notificationResults"
                and r["data"].get("assessmentType") == "zeroRecipients"
                and zero_criteria_match(r["data"].get("criteria"), criteria)
            ),
            None,
        )
        if previous:
            plan.update(
                communicationChecked=True, communicationComplete=True, zeroAssessmentRef=previous["recordId"]
            )
        else:
            plan["route"] = "zeroRecipients"
    elif targets:
        check(
            h["riskFinding"] != "noRisk",
            "clearedFindingPolicyRequired",
            "A cleared finding requires a communication-policy decision.",
        )
        plan.update(
            route="prepare",
            messageOperationRef=reference(
                "MESSAGE-PLAN", dict(incidentId=incident["incidentId"], concernKey=key, targets=targets)
            ),
            prepareContext=dict(
                concernStatus="Confirmed concern" if h["riskFinding"] == "confirmed" else "Suspected concern",
                productRef=criteria["productId"],
                recipientCount=len(targets),
                targetOrderRefs=", ".join(l["orderId"] for t in targets for l in t["orderLinks"]),
                priorResultsRef=h["notificationResultsRef"] or "None",
            ),
        )
    elif queue:
        first = queue[0]
        plan.update(
            route="followUp",
            followUpContext=dict(
                recipientRef=first["customerId"],
                priorAttemptRef=first["priorAttemptRef"],
                priorFailureReason=first["reason"],
                followUpOutstanding="Record the action, observed outcome and any contact evidence. Unresolved work remains open.",
                priorResultsRef=h["notificationResultsRef"] or "See saved attempt history",
                queue=queue,
                workRef=reference(
                    "FOLLOWUP-WORK",
                    dict(
                        incidentId=incident["incidentId"], concernKey=key, followUpTargets=queue, **work_ref
                    ),
                ),
            ),
        )
    else:
        plan.update(
            communicationChecked=True,
            communicationComplete=completion_rule != CONTACT_REQUIRED or not accepted,
        )
        if not plan["communicationComplete"]:
            plan["pendingWork"] = list(dict.fromkeys([*plan["pendingWork"], "contactCompletionPolicy"]))
    return plan


class CommunicationWorkers:
    def __init__(self, store, completion_rule=CONTACT_REQUIRED):
        self.store, self.completion_rule = store, completion_rule

    def load(self, value):
        try:
            caller = caller_input(value)
            note = value.get("recoveryNote")
            if value.get("bRecoveryAcknowledged") is True and isinstance(note, str) and note.strip():
                saved_case = self.store.read_case(caller["incidentId"])
                if not saved_case:
                    raise CheckFailure(
                        "incidentNotFound", "The incident does not exist in the shared store.", "missingIncident"
                    )
                incident = saved_case["incident"]
                check(
                    incident["incidentRevision"] >= caller["incidentRevision"],
                    "staleRevision",
                    "The saved incident revision is behind the caller revision.",
                )
                caller = {
                    **caller,
                    "incidentRevision": incident["incidentRevision"],
                    "handover": incident["handover"],
                }
            saved = current(self.store, caller)
            h = saved["incident"]["handover"]
            return {
                "bLoad": dict(
                    status="loaded",
                    snapshot={**caller, "handover": h},
                    priorResultsRef=h["notificationResultsRef"],
                    priorAttemptCount=sum(r["kind"] == "notificationAttempt" for r in saved["records"]),
                )
            }
        except Exception as error:
            return {"bLoad": dict(status=getattr(error, "status", "failed"), **failure(error))}

    def assess(self, value):
        try:
            caller = caller_input(value)
            loaded = value.get("bLoad")
            check(
                isinstance(loaded, dict),
                "invalidWorkerContext",
                "The previous task result is missing or invalid.",
            )
            check(
                loaded.get("status") == "loaded",
                "incidentNotLoaded",
                "Load the saved incident before assessing communication.",
            )
            prior = caller_input(loaded.get("snapshot"))
            saved = current(self.store, caller)
            rev = caller["incidentRevision"]
            loop = any(
                r["kind"] == "reviewDecision"
                and r["revision"] == rev
                and r["data"].get("decision") == "communication"
                and r["data"].get("reviewerAuthorised") is True
                for r in saved["records"]
            )
            check(
                prior["incidentId"] == caller["incidentId"]
                and (prior["incidentRevision"] == rev or loop and prior["incidentRevision"] < rev),
                "staleLoadContext",
                "The load result is for a different case or revision.",
            )
            return {"bPlan": build_plan(saved, self.completion_rule)}
        except Exception as error:
            return {"bPlan": dict(route="failed", **failure(error))}

    def record_no_recipients(self, value):
        try:
            caller = caller_input(value)
            plan = value.get("bPlan")
            check(
                isinstance(plan, dict),
                "invalidWorkerContext",
                "The previous task result is missing or invalid.",
            )
            incident, rev = caller["incidentId"], caller["incidentRevision"]
            check(
                plan.get("route") == "zeroRecipients"
                and plan.get("incidentId") == incident
                and plan.get("assessedRevision") == rev,
                "invalidZeroPlan",
                "A zero-recipient assessment for this case and revision is required.",
            )
            saved = current(self.store, caller, True)
            criteria = plan.get("criteria")
            identity = dict(incidentId=incident, criteria=criteria)
            op, ref = reference("ZERO-OP", identity), reference("ZERO", identity)
            prior = next(
                (
                    r
                    for r in saved["records"]
                    if r["recordId"] == plan.get("zeroRecordId")
                    and r["kind"] == "notificationResults"
                    and r["data"].get("assessmentType") == "zeroRecipients"
                ),
                None,
            )
            if (
                prior
                and prior["data"].get("assessedRevision") == rev
                and prior["data"].get("criteria") == criteria
            ):
                check(
                    prior["revision"] == saved["incident"]["incidentRevision"]
                    and op == plan.get("zeroOperationId")
                    and prior["recordId"] == ref,
                    "staleRevision",
                    "The earlier zero result cannot represent later case work.",
                )
                return {"bZero": dict(status="saved", savedRevision=prior["revision"], lookupRef=ref)}
            assessed = assessment(saved)
            check(
                assessed["recipients"] == plan.get("recipients") == plan.get("targets") == []
                and assessed["criteria"] == criteria
                and op == plan.get("zeroOperationId")
                and ref == plan.get("zeroRecordId"),
                "invalidZeroPlan",
                "The lookup does not support this zero result.",
            )
            h = saved["incident"]["handover"]
            change = self.store.save_change(
                dict(
                    incidentId=incident,
                    expectedRevision=rev,
                    operationId=op,
                    owner="B",
                    changeKind="recordZeroRecipients",
                    handover={
                        **h,
                        "outstandingActions": [
                            a for a in h["outstandingActions"] if a != "customerCommunication"
                        ],
                    },
                    records=[
                        dict(
                            recordId=ref,
                            kind="notificationResults",
                            data=dict(
                                assessmentType="zeroRecipients",
                                criteria=criteria,
                                assessedRevision=rev,
                                recipientCount=0,
                            ),
                            links=[
                                dict(targetRecordId=criteria["lookupEvidenceRef"], relation="basedOnLookup")
                            ],
                        )
                    ],
                )
            )
            check(
                change["savedRevision"] == change["currentRevision"],
                "staleRevision",
                "Later case work exists.",
            )
            return {"bZero": dict(status="saved", savedRevision=change["savedRevision"], lookupRef=ref)}
        except Exception as error:
            return {"bZero": dict(status="failed", **failure(error))}
