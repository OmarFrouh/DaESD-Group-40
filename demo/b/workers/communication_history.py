from further_work import active_communication_work, linked, work_superseded


def contact_for(snapshot, attempt, order_id):
    follow = next(
        (
            r
            for r in reversed(snapshot["records"])
            if r["kind"] == "followUp"
            and linked(snapshot, r["recordId"], attempt["recordId"], "priorAttempt")
        ),
        None,
    )
    if not follow:
        return False
    data, attempted = follow["data"], attempt["data"]
    if (
        data.get("followUpOutcome") != "contactEvidenced"
        or data.get("followUpAction") not in ("manualContact", "alternateContact")
        or data.get("customerId") != attempted["customerId"]
    ):
        return False
    return any(
        e["recordId"] == data.get("followUpEvidenceRef")
        and e["kind"] in ("evidence", "followUp")
        and e["data"].get("evidenceType") == "customerContact"
        and e["data"].get("customerId") == attempted["customerId"]
        and e["data"].get("concernKey") == attempted["concernKey"]
        and isinstance(e["data"].get("orderIds"), list)
        and all(isinstance(i, str) for i in e["data"]["orderIds"])
        and order_id in e["data"]["orderIds"]
        and linked(snapshot, follow["recordId"], e["recordId"], "contactEvidence")
        for e in snapshot["records"]
    )


def repeat_scope(snapshot):
    work = active_communication_work(snapshot) or next(
        (
            r
            for r in reversed(snapshot["records"])
            if r["kind"] == "furtherWork"
            and not work_superseded(snapshot, r)
            and r["data"].get("action") in ("both", "communication")
        ),
        None,
    )
    if not work or work["data"].get("communicationTargetIds") is None:
        return None
    targets = work["data"]["communicationTargetIds"]
    if (
        not isinstance(targets, list)
        or not targets
        or not all(isinstance(i, str) and i.strip() for i in targets)
    ):
        raise ValueError("Invalid saved recipient scope.")
    review = next(
        (
            r
            for r in snapshot["records"]
            if r["recordId"] == work["data"].get("sourceReviewId")
            and r["kind"] == "reviewDecision"
            and r["data"].get("reviewerAuthorised") is True
        ),
        None,
    )
    if (
        not review
        or review["owner"] != "B"
        or review["revision"] != work["revision"]
        or review["data"].get("decision") != work["data"]["action"]
        or not isinstance(review["data"].get("reviewedEvidenceReferences"), list)
        or not all(isinstance(i, str) for i in review["data"]["reviewedEvidenceReferences"])
        or not linked(snapshot, work["recordId"], review["recordId"], "authorisedBy")
        or not linked(snapshot, review["recordId"], work["recordId"], "requestsWork")
    ):
        raise ValueError("Scoped communication requires its saved authorised review and exact work links.")
    baseline = next(
        (
            r
            for r in reversed(snapshot["records"])
            if r["kind"] == "lookup" and r["revision"] < work["revision"]
        ),
        None,
    )
    if (
        not baseline
        or baseline["data"].get("productId") != snapshot["incident"]["handover"]["productId"]
        or not isinstance(baseline["data"].get("orderLinks"), list)
    ):
        raise ValueError("The scoped request does not cover this product/lookup.")
    ids = [l["orderId"] for l in baseline["data"]["orderLinks"]]
    if not all(isinstance(i, str) for i in ids):
        raise ValueError("Invalid baseline order scope.")
    return dict(
        work=work,
        targetIds=targets,
        orderIds=ids,
        retainedAttemptRefs=review["data"]["reviewedEvidenceReferences"],
    )


def attempt_for_work(snapshot, attempt, work):
    return attempt["revision"] > work["revision"] and any(
        r["kind"] == "notificationResults"
        and isinstance(r["data"].get("criteria"), dict)
        and r["data"]["criteria"].get("workRequestRef") == work["recordId"]
        and linked(snapshot, attempt["recordId"], r["recordId"], "notificationResults")
        for r in snapshot["records"]
    )


def recipient_history(snapshot, customer_id, key):
    scope = repeat_scope(snapshot)
    return [
        r
        for r in snapshot["records"]
        if r["kind"] == "notificationAttempt"
        and r["data"].get("customerId") == customer_id
        and (
            r["data"].get("concernKey") == key
            or scope
            and customer_id not in scope["targetIds"]
            and r["recordId"] in scope["retainedAttemptRefs"]
        )
    ]


def communication_actions(actions, complete, follow_up, contact_required):
    result = [
        a
        for a in actions
        if a not in ("customerCommunication", "followUp", "contactCompletionPolicy", "recipientScopeDecision")
    ]
    if not complete:
        result.append("customerCommunication")
    if follow_up:
        result.append("followUp")
    if not complete and contact_required:
        result.append("contactCompletionPolicy")
    return list(dict.fromkeys(result))
