"""Correlate a sequential service job with the operator's native completed Form."""
import json
import time

from indexed_read import is_missing
from reviewer_evidence import CompletionEvidencePending, read_trusted_completion, timestamp

SERVICE = {"PrepareCommunication": "SendAndRecord", "FollowUpContact": "RecordFollowUp",
           "AuthorisedReview": "ValidateAndSaveReview"}
SUBMISSION = {"PrepareCommunication": ("messageSummary", "notificationChannel"),
              "FollowUpContact": ("followUpAction", "followUpOutcome", "followUpReason", "followUpEvidenceRef"),
              "AuthorisedReview": ("reviewDecision", "reviewReason", "requestedWork")}
DISPLAY = ("findingsSummary", "saleStatus", "affectedOrderRefs", "contactOutcomes",
           "outstandingActionsSummary", "priorResultsRef", "reviewFeedback")


def completion_evidence_retry(error, retries):
    if isinstance(error, CompletionEvidencePending) and retries > 1:
        return dict(retries=retries - 1, retryBackOff=1000, errorMessage=str(error))
    return None


def _lookup(client, process_key, element, expected, service_key, case):
    service = client.request("GET", "/element-instances/" + service_key)
    if (service["processInstanceKey"] != process_key or service["state"] != "ACTIVE"
            or service["elementId"] != SERVICE[element]):
        raise ValueError("Operator completion is not correlated to the current service occurrence.")
    tasks = client.request("POST", "/user-tasks/search", {
        "filter": dict(processInstanceKey=process_key, elementId=element, state="COMPLETED"),
        "sort": [dict(field="completionDate", order="DESC")], "page": {"limit": 2}})["items"]
    if not tasks:
        return None
    task = tasks[0]
    if not task.get("completionDate") or (len(tasks) > 1 and task["completionDate"] == tasks[1]["completionDate"]):
        raise ValueError("The current operator task completion is ambiguous.")
    if task["processInstanceKey"] != process_key:
        raise ValueError("Task belongs to another process.")
    scope = {key: task[key] for key in ("processInstanceKey", "elementInstanceKey", "userTaskKey")}
    variables = client.request("POST", "/variables/search", {
        "filter": dict(processInstanceKey=process_key, scopeKey=scope["elementInstanceKey"]), "page": {"limit": 100}})
    fields = {}
    for variable in variables["items"]:
        full = client.request("GET", "/variables/" + variable["variableKey"]) if variable.get("isTruncated") else variable
        fields[variable["name"]] = json.loads(full["value"])
    names = SUBMISSION[element]
    if any(name not in fields for name in names):
        return None
    submission = {name: fields[name] for name in names}
    if (json.dumps(submission, sort_keys=True) != json.dumps(expected, sort_keys=True)
            or fields.get("incidentId") != case["incidentId"] or type(fields.get("incidentRevision")) is not int
            or fields["incidentRevision"] != case["incidentRevision"]):
        return None
    if timestamp(task["completionDate"]) > timestamp(service["startDate"]):
        raise ValueError("Operator completion is later than this service occurrence.")
    evidence = read_trusted_completion(client, scope)
    evidence.update(elementId=element, incidentId=fields["incidentId"], incidentRevision=fields["incidentRevision"], submission=submission)
    for key in ("recipientRef", "priorAttemptRef"):
        if isinstance(fields.get(key), str):
            evidence[key] = fields[key]
    if element == "AuthorisedReview":
        evidence["reviewContext"] = {key: fields[key] for key in DISPLAY}
    return evidence


def read_operator_completion(client, process_instance_key, element_id, expected_submission,
                             service_element_instance_key, expected_case, wait_seconds=15):
    deadline = time.monotonic() + wait_seconds
    while True:
        try:
            result = _lookup(client, process_instance_key, element_id, expected_submission, service_element_instance_key, expected_case)
            if result is not None:
                return result
        except Exception as error:
            if not isinstance(error, CompletionEvidencePending) and not is_missing(error):
                raise
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise CompletionEvidencePending("The current operator completion evidence is not yet available.")
        time.sleep(min(0.3, remaining))
