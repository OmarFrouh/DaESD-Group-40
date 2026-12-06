"""Save authorised review decisions and their linked further work in one case revision."""
import re

from case_data import parse_handover_input
from communication_data import reference
from communication_workers import current
from further_work import communication_fulfilled, investigation_fulfilled, pending_further_work
from review_evidence import analyse_review
from review_policy import parse_review_policy, review_completion_rule
from reviewer_evidence import nonblank, timestamp
from storage import StaleRevisionError


class ReviewCheck(Exception):
    def __init__(self, code, message, route="recover"):
        super().__init__(message)
        self.code, self.route = code, route


def check(condition, code, message, route="recover"):
    if not condition:
        raise ReviewCheck(code, message, route)


def issue(error):
    if isinstance(error, ReviewCheck):
        return dict(diagnosticCode=error.code, diagnosticMessage=str(error))
    return dict(diagnosticCode="staleRevision" if isinstance(error, StaleRevisionError) else "reviewEvidenceUnavailable",
                diagnosticMessage="Reload the saved case and repair missing, stale or unreconciled review evidence.")


def validate_submission(data):
    check(isinstance(data, dict) and set(data) == {"requestedWork", "reviewDecision", "reviewReason"}
          and data["reviewDecision"] in ("closed", "communication", "investigate", "both") and nonblank(data["reviewReason"]),
          "invalidReviewSubmission", "Choose a valid decision and give a nonblank reason.", "correct")
    work = data["requestedWork"]
    valid = (work is None or isinstance(work, str) and not work.strip()) if data["reviewDecision"] == "closed" else nonblank(work)
    check(valid, "requestedWorkRequired", "Further work requires a nonblank requested-work description; closure must not hide new requested work.", "correct")


def requested_items(submitted, snapshot):
    text = submitted["requestedWork"] or ""
    decision = submitted["reviewDecision"]

    def labelled(label):
        match = re.search(r"^" + label + r":[ \t]*(.+)$", text, re.I | re.M)
        return match[1].strip() if match else ""

    investigation = labelled("Investigation") if decision == "both" else text.strip() if decision == "investigate" else ""
    communication = labelled("Communication") if decision == "both" else text.strip() if decision == "communication" else ""
    if decision == "both":
        check(investigation and communication and investigation != communication, "combinedWorkRequired",
              "Give two distinct lines: Investigation: <work> and Communication: <work>. A investigates first.", "correct")
    recipients = labelled("Recipients")
    targets = None
    if recipients:
        known = list(dict.fromkeys(o["customerId"] for o in snapshot["orders"]))
        targets = known if recipients.lower() == "all" else sorted(set(i.strip() for i in recipients.split(",")))
        check(set(targets).issubset(known), "unknownRequestedRecipient", "Recipients must identify actual affected customers, or all.", "correct")
    return investigation, communication, targets


def further_work(snapshot, pending, decision, items):
    investigation, communication, targets = items
    investigations, communications, carried_targets, carries = [], [], [], []
    for work in pending:
        data = work["data"]
        needs_i = data["action"] in ("both", "investigate") and not investigation_fulfilled(snapshot, work)
        needs_c = data["action"] in ("both", "communication") and not communication_fulfilled(snapshot, work)
        if decision == "communication":
            check(not needs_i, "investigationFirstRequired",
                  "Outstanding investigation must return to A before communication-only work can proceed.", "correct")
        if (needs_i and not investigation) or (needs_c and not communication):
            continue
        carries.append(work["recordId"])
        if needs_i:
            investigations.extend(data["investigationActions"])
        if needs_c:
            communications.extend(data["communicationActions"])
            carried_targets.extend(data.get("communicationTargetIds") or [])
    if investigation:
        investigations.append(investigation)
    if communication:
        communications.append(communication)
    return dict(investigationActions=list(dict.fromkeys(investigations)), communicationActions=list(dict.fromkeys(communications)),
                communicationTargetIds=sorted(set((targets or []) + carried_targets)) if targets is not None or carried_targets else None,
                carriedForwardWorkRefs=carries)


class ReviewWorkers:
    def __init__(self, store, policy):
        self.store = store
        self.policy = parse_review_policy(policy)
        self.rule = review_completion_rule(self.policy)

    def authority(self, caller, proof, submitted):
        check(isinstance(proof, dict) and proof.get("elementId") == "AuthorisedReview"
              and all(proof.get(k) == caller[k] for k in ("incidentId", "incidentRevision"))
              and proof.get("submission") == submitted,
              "reviewOccurrenceMismatch", "The decision must match the actual completed review task and revision.")
        try:
            timestamp(proof.get("timestamp"))
            valid = True
        except (TypeError, ValueError, AttributeError):
            valid = False
        check(valid and proof.get("actorId") in self.policy["reviewerIds"] and re.fullmatch("[0-9]+-[0-9]+", proof.get("auditLogKey") or "")
              and all(re.fullmatch("[0-9]+", proof.get(k) or "") for k in ("processInstanceKey", "elementInstanceKey", "userTaskKey")),
              "reviewerNotAuthorised", "The authenticated completing user is not a reviewer in the explicitly enabled local policy.")

    def assemble(self, value):
        try:
            caller = parse_handover_input(value)
            previous = value.get("bReview")
            feedback = previous.get("feedback") if isinstance(previous, dict) else ""
            analysis = analyse_review(current(self.store, caller), feedback if isinstance(feedback, str) else "", self.rule)
            evidence = {key: analysis[key] for key in ("fingerprint", "closureBlockers", "reviewContext")}
            evidence.update(status="ready", incidentId=caller["incidentId"], reviewedRevision=caller["incidentRevision"])
        except Exception as error:
            evidence = dict(status="failed", **issue(error))
        return {"bEvidence": evidence}

    def review(self, value, completion):
        try:
            result = self._review(value, completion)
        except Exception as error:
            problem = issue(error)
            result = dict(route=getattr(error, "route", "recover"), feedback=problem["diagnosticMessage"], **problem)
        return {"bReview": result}

    def _review(self, value, completion):
        caller = parse_handover_input(value)
        incident, revision = caller["incidentId"], caller["incidentRevision"]
        submitted = value.get("bReviewSubmission")
        self.authority(caller, completion, submitted)
        validate_submission(submitted)
        decision = submitted["reviewDecision"]
        evidence = value.get("bEvidence")
        check(isinstance(evidence, dict) and evidence.get("status") == "ready" and evidence.get("incidentId") == incident
              and evidence.get("reviewedRevision") == revision and isinstance(evidence.get("fingerprint"), str),
              "staleReviewContext", "Review evidence must match the actual reviewed case revision.")
        context = evidence["reviewContext"]
        check(isinstance(context, dict) and context == completion.get("reviewContext"), "reviewDisplayMismatch",
              "The actual review Form context differs from the assembled saved evidence.")
        occurrence = {k: completion[k] for k in ("processInstanceKey", "elementInstanceKey", "userTaskKey")}
        operation = reference("REVIEW-OP", dict(incidentId=incident, **occurrence))
        review_id = reference("REVIEW", dict(operationId=operation))
        work_ref = reference("WORK", dict(operationId=operation))
        prior = next((r for r in self.store.list_records(incident, "reviewDecision") if r["recordId"] == review_id), None)
        if prior:
            data = prior["data"]
            check(data["submission"] == submitted and data["operatorCompletion"] == completion and data["policy"] == self.policy
                  and data["fingerprint"] == evidence["fingerprint"] and self.store.get_incident(incident)["incidentRevision"] == prior["revision"],
                  "staleReviewReplay", "The earlier review has changed content or a later case revision.")
            if decision == "closed":
                check(not analyse_review(self.store.read_case(incident), "", self.rule)["closureBlockers"], "requiredActionsIncomplete",
                      "The previously authorised closure is no longer supported by the current saved evidence.")
            return data["workerResult"]

        def validate(snapshot):
            self.authority(caller, completion, submitted)
            analysis = analyse_review(snapshot, context.get("reviewFeedback", ""), self.rule)
            check(analysis["fingerprint"] == evidence["fingerprint"], "staleReviewEvidence", "Saved evidence changed after the review was assembled.")
            check(analysis["reviewContext"] == context, "reviewDisplayMismatch", "The displayed review summary does not match the saved case facts.")
            if decision == "closed":
                check(not analysis["closureBlockers"], "requiredActionsIncomplete", "\n".join(analysis["closureBlockers"]), "correct")
            return analysis

        snapshot = current(self.store, caller)
        analysis = validate(snapshot)
        items = requested_items(submitted, snapshot)
        pending = further_work(snapshot, pending_further_work(snapshot), decision, items)
        saved_revision = revision + 1
        result = dict(route="return", savedRevision=saved_revision, reviewerAuthorised=True)
        if decision == "closed":
            result.update(requiredActionsComplete=True, result=dict(incidentId=incident, action="closed", authorisedReviewId=review_id))
        elif decision == "communication":
            result.update(route="communication", workRef=work_ref)
        else:
            result["result"] = dict(incidentId=incident, action=decision, furtherWorkRef=work_ref)
        authority = dict(reviewerId=completion["actorId"], policyId=self.policy["policyId"], scope="fictionalLocalRehearsal", groupBusinessPolicyAgreed=self.policy["groupBusinessPolicyAgreed"])
        shared = dict(incidentId=incident, reviewedRevision=revision, savedRevision=saved_revision, authority=authority, reviewerAuthorised=True)
        references = [r["recordId"] for r in snapshot["records"]]
        data = dict(**shared, decision=decision, reason=submitted["reviewReason"], submission=submitted, reviewerId=completion["actorId"],
                    policy=self.policy, requiredActionsComplete=not analysis["closureBlockers"], fingerprint=analysis["fingerprint"],
                    reviewContext=context, reviewedEvidenceReferences=references, operatorCompletion=completion, workerResult=result,
                    status="authorisedPendingAVerification" if decision == "closed" else "furtherWorkSaved")
        links = [dict(targetRecordId=r, relation="reviewEvidence") for r in references]
        records = [dict(recordId=review_id, kind="reviewDecision", data=data, links=links)]
        handover = snapshot["incident"]["handover"]
        actions = list(handover["outstandingActions"])
        if decision == "closed":
            actions = [a for a in actions if a not in ("authorisedReview", "customerCommunication", "followUp", "contactCompletionPolicy")]
        else:
            links.append(dict(targetRecordId=work_ref, relation="requestsWork"))
            order = (["investigation"] if items[0] else []) + (["communication"] if items[1] else [])
            work_data = dict(**shared, **pending, action=decision, requestedWork=submitted["requestedWork"], executionOrder=order, sourceReviewId=review_id)
            work_links = [dict(targetRecordId=review_id, relation="authorisedBy")]
            work_links.extend(dict(targetRecordId=r, relation="supersedesWork") for r in pending["carriedForwardWorkRefs"])
            records.append(dict(recordId=work_ref, kind="furtherWork", data=work_data, links=work_links))
            actions.append("authorisedReview")
            if items[0]:
                actions.append("investigation")
            if items[1]:
                actions.append("customerCommunication")
        def validate_locked(locked):
            validate(locked)

        self.store.save_change(dict(incidentId=incident, expectedRevision=revision, operationId=operation, owner="B", changeKind="saveAuthorisedReview",
                                    handover={**handover, "outstandingActions": list(dict.fromkeys(actions))}, records=records), validate_locked)
        return result
