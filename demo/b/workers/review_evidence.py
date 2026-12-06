"""Build the review Form from saved case, listing and contact evidence."""
from communication_data import reference
from communication_history import contact_for, recipient_history
from communication_policy import CONTACT_REQUIRED
from communication_workers import assessment, build_plan, zero_criteria_match
from further_work import pending_further_work


def analyse_review(snapshot, feedback="", completion_rule=CONTACT_REQUIRED):
    if snapshot["schemaVersion"] != 2:
        raise ValueError("Review requires the journal-aware schema.")
    assessed = assessment(snapshot)
    criteria, recipients = assessed["criteria"], assessed["recipients"]
    plan = build_plan(snapshot, completion_rule)
    handover = snapshot["incident"]["handover"]

    def records(kind):
        return [record for record in snapshot["records"] if record["kind"] == kind]

    for work in records("furtherWork"):
        data = work["data"]
        if (data["action"] not in ("communication", "both", "investigate")
                or any(not isinstance(data[key], list) or any(not isinstance(a, str) or not a.strip() for a in data[key])
                       for key in ("communicationActions", "investigationActions"))):
            raise ValueError("Further-work records are incomplete.")
    investigations = records("investigation")
    if (not records("report") or not investigations or
            any(investigations[-1]["data"].get(k) != handover[k] for k in ("riskFinding", "findings"))):
        raise ValueError("The report/current investigation evidence is incomplete.")

    attempts = records("notificationAttempt")
    for entry in snapshot["journal"]:
        if entry["state"] != "terminal" or not any(
            a["data"].get("operationId") == entry["operationId"] and a["data"]["status"] == entry["result"]["outcome"]
            and a["data"]["timestamp"] == entry["result"]["timestamp"] for a in attempts
        ):
            raise ValueError("Notification work or journal acceptance still needs reconciliation.")
    results = records("notificationResults")
    completed_batches = {r["data"].get("batchRef") for r in results if r["data"].get("stage") == "sendComplete"}
    if any(r["data"].get("stage") == "pendingSend" and r["recordId"] not in completed_batches for r in results):
        raise ValueError("Notification work or journal acceptance still needs reconciliation.")

    blockers = []
    risk = handover["riskFinding"]
    if risk != "confirmed":
        blockers.append("Cleared-finding closure policy is not agreed." if risk == "noRisk" else "Investigation has not confirmed the finding.")
    containment = records("containment")
    suspended = handover["saleStatus"] == "suspended" and any(
        r["data"].get("action") == "suspended" and r["data"].get("productId") == handover["productId"]
        for r in containment
    )
    no_suspension_recorded = any(
        r["data"].get("action") == "notSuspended"
        and r["data"].get("productId") == handover["productId"]
        and r["data"].get("saleStatus") == snapshot["product"]["saleStatus"]
        and r["data"].get("saleStatus") == handover["saleStatus"]
        and isinstance(r["data"].get("reason"), str) and r["data"]["reason"].strip()
        and isinstance(r["data"].get("approvedBy"), str) and r["data"]["approvedBy"].strip()
        for r in containment
    )
    if not (suspended or no_suspension_recorded):
        blockers.append(
            "Confirmed-case closure requires either a saved suspension or an authorised no-suspension decision matching the actual listing and sale status."
        )
    order_ids = [link["orderId"] for recipient in recipients for link in recipient["orderLinks"]]
    if not recipients:
        complete = any(r["data"].get("assessmentType") == "zeroRecipients" and zero_criteria_match(r["data"].get("criteria"), criteria) for r in results)
        if not complete:
            blockers.append("The successful zero-recipient assessment has not been saved.")
    else:
        complete = plan["communicationComplete"]
        if completion_rule == CONTACT_REQUIRED:
            for recipient in recipients:
                customer = recipient["customerId"]
                history = recipient_history(snapshot, customer, criteria["concernKey"])
                for link in recipient["orderLinks"]:
                    order = link["orderId"]
                    latest = next((a for a in reversed(history) if order in a["data"].get("orderIds", [])), None)
                    if not latest or not contact_for(snapshot, latest, order):
                        blockers.append(f"Saved contact evidence is required for {customer}/{order}.")
        scope = plan.get("scopeDecisionRequired")
        if scope:
            blockers.append(f"A separate recipient-scope decision is required for {', '.join(scope['customerIds'])}; orders {', '.join(scope['orderIds'])}.")
        if not complete:
            blockers.append("Saved contact evidence is required for every affected order; sending and follow-up must be complete."
                            if completion_rule == CONTACT_REQUIRED else
                            "Sending is incomplete or failed notices have unresolved follow-up. Accepted sending does not verify delivery or contact.")
    for action in handover["outstandingActions"]:
        if action != "authorisedReview" and not (complete and action in ("customerCommunication", "contactCompletionPolicy", "followUp", "recipientScopeDecision")):
            blockers.append(f"Outstanding action: {action}.")
    for work in pending_further_work(snapshot):
        blockers.append(f"Further work remains: {work['recordId']}.")
    blockers = list(dict.fromkeys(blockers))
    outcomes = []
    for a in attempts:
        data = a["data"]
        orders = ", ".join(data["orderIds"]) if isinstance(data.get("orderIds"), list) else "?"
        outcomes.append(f"{a['recordId']}: {data['customerId']}; orders {orders}; provider {data['status']} (not proof of contact).")
    for follow in records("followUp"):
        data = follow["data"]
        if data.get("followUpOutcome"):
            outcomes.append(f"{follow['recordId']}: {data['customerId']}; follow-up {data['followUpOutcome']}; evidence {data.get('followUpEvidenceRef') or 'none'}.")
    summary = ("Required work complete; authorised review is due." if completion_rule == CONTACT_REQUIRED else
               "Required sending/follow-up work complete under the accepted-sending demo rule; delivery/contact are unverified unless separately evidenced. Authorised review is due.")
    containment_summary = "; ".join(f"{r['recordId']} ({r['data']['action']})" for r in containment) or "None recorded"
    context = dict(findingsSummary=f"{risk}: {handover['findings']}\nUncertainties: {'; '.join(handover['uncertainties']) or 'None recorded'}\nContainment: {containment_summary}",
                   saleStatus=snapshot["product"]["saleStatus"], affectedOrderRefs=", ".join(order_ids) or "No matching purchases (saved lookup).",
                   contactOutcomes="\n".join(outcomes) or "No notification attempts recorded.", outstandingActionsSummary="\n".join(blockers) or summary,
                   priorResultsRef=handover.get("notificationResultsRef") or plan.get("zeroAssessmentRef") or "None", reviewFeedback=feedback)
    return dict(fingerprint=reference("REVIEW-EVIDENCE", snapshot), closureBlockers=blockers, communicationComplete=complete, reviewContext=context)
