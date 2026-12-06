import json
import os
from copy import deepcopy
from pathlib import Path

from communication_policy import ACCEPTED_SENDING, CONTACT_REQUIRED

POLICIES = {
    "local-notification-rehearsal-v1": CONTACT_REQUIRED,
    "local-notification-accepted-demo-v1": ACCEPTED_SENDING,
}


def parse_demo_policy(value):
    if (
        not isinstance(value, dict)
        or value.get("policyId") not in POLICIES
        or value.get("contactCompletion") != POLICIES[value["policyId"]]
        or value.get("simulationOnly") is not True
        or not isinstance(value.get("operatorIds"), list)
        or not value["operatorIds"]
        or not all(isinstance(i, str) and i.strip() and i != "*" for i in value["operatorIds"])
        or value.get("messageApproval") != "operatorPreparationForLocalSimulation"
        or value.get("unresolvedFollowUp") != "reviewWithWorkOutstanding"
        or type(value.get("groupBusinessPolicyAgreed")) is not bool
    ):
        raise ValueError("Unsupported local notification rehearsal policy.")
    return deepcopy(value)


def read_demo_policy(env=None):
    path = (os.environ if env is None else env).get("BRFN_NOTIFICATION_POLICY_PATH", "")
    if not path.strip():
        raise ValueError("Set BRFN_NOTIFICATION_POLICY_PATH explicitly to enable the local simulator.")
    return parse_demo_policy(json.loads((Path(__file__).resolve().parents[2] / path).read_text(encoding="utf-8")))


def read_simulation_controls(env=None):
    scenario = (os.environ if env is None else env).get("BRFN_NOTIFICATION_SCENARIO", "accept-all")
    controls = {
        "accept-all": {},
        "mixed": {"CUS-02": "failed"},
        "unavailable-second": {"CUS-02": "serviceUnavailable"},
        "interrupt-first": {"CUS-01": "interruptAfterCommit"},
        "unknown-first": {"CUS-01": "acceptanceUnknown"},
    }
    if scenario not in controls:
        raise ValueError("Unsupported local notification scenario.")
    return controls[scenario]
