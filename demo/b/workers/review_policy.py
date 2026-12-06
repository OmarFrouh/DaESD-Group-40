import json
import os
from copy import deepcopy
from pathlib import Path

from communication_policy import CONTACT_REQUIRED, ACCEPTED_SENDING

RULES = {
    "local-review-rehearsal-v1": {
        "confirmedSuspendedWithContactEvidenceOrSavedZero",
        "confirmedContainmentDecidedWithContactEvidenceOrSavedZero",
    },
    "local-review-accepted-demo-v1": {
        "confirmedSuspendedWithAcceptedSendingOrSavedZero",
        "confirmedContainmentDecidedWithAcceptedSendingOrSavedZero",
    },
}


def parse_review_policy(value):
    if not isinstance(value, dict):
        raise ValueError("An explicit review policy is required.")
    ids = value.get("reviewerIds")
    if (value.get("policyId") not in RULES or value.get("closureRule") not in RULES[value["policyId"]]
            or value.get("simulationOnly") is not True or type(value.get("groupBusinessPolicyAgreed")) is not bool
            or value.get("caseClosureOwner") != "A" or not isinstance(ids, list) or not ids
            or any(not isinstance(i, str) or not i.strip() or i.strip() == "*" for i in ids)):
        raise ValueError("Unsupported local rehearsal review policy.")
    return deepcopy(value)


def review_completion_rule(policy):
    return ACCEPTED_SENDING if policy["policyId"] == "local-review-accepted-demo-v1" else CONTACT_REQUIRED


def assert_matching_policies(notification, review):
    if notification["contactCompletion"] != review_completion_rule(review):
        raise ValueError("Notification and review completion policies must match.")


def read_review_policy(env=None):
    path = (os.environ if env is None else env).get("BRFN_REVIEW_POLICY_PATH", "")
    if not path.strip():
        raise ValueError("Set BRFN_REVIEW_POLICY_PATH explicitly before enabling review workers.")
    return parse_review_policy(json.loads((Path(__file__).resolve().parents[2] / path).read_text(encoding="utf-8")))
