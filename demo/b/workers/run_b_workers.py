"""Poll Camunda for Functionality B jobs and run the matching Python handlers."""

import os
import signal
import sys
from contextlib import closing
from pathlib import Path
from threading import Event

from case_data import parse_handover_input
from communication_workers import CommunicationWorkers
from notification_adapter import NotificationAdapter
from notification_policy import read_demo_policy, read_simulation_controls
from notification_workers import NotificationWorkers
from operator_completion import completion_evidence_retry, read_operator_completion
from review_policy import assert_matching_policies, read_review_policy
from review_workers import ReviewWorkers
from reviewer_evidence import CompletionEvidencePending

DEMO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DEMO))
from camunda import Camunda, CamundaError
from storage import CaseStore


OPERATOR_TASKS = {
    "brfn-b-send-and-record": ("PrepareCommunication", "bMessageDraft", "bSend"),
    "brfn-b-record-follow-up": ("FollowUpContact", "bFollowUpSubmission", "bFollowUp"),
    "brfn-b-save-review": ("AuthorisedReview", "bReviewSubmission", "bReview"),
}


def build_handlers(store, adapter, notification_policy, review_policy, controls=None):
    assert_matching_policies(notification_policy, review_policy)
    communication = CommunicationWorkers(store, notification_policy["contactCompletion"])
    notifications = NotificationWorkers(store, adapter, notification_policy, controls or {})
    reviews = ReviewWorkers(store, review_policy)

    return {
        "brfn-b-load-incident": communication.load,
        "brfn-b-assess-communication": communication.assess,
        "brfn-b-record-no-recipients": communication.record_no_recipients,
        "brfn-b-send-and-record": notifications.send,
        "brfn-b-record-follow-up": notifications.follow_up,
        "brfn-b-assemble-review": reviews.assemble,
        "brfn-b-save-review": reviews.review,
    }


def process_job(client, handlers, job, canonical_type=None):
    job_type = canonical_type or job["type"]
    handler = handlers[job_type]
    values = job["variables"]
    route = f"/jobs/{job['jobKey']}"
    operator_task = OPERATOR_TASKS.get(job_type)
    if operator_task is None:
        result = handler(values)
    else:
        element, submission, result_key = operator_task
        try:
            evidence = read_operator_completion(
                client, job["processInstanceKey"], element, values.get(submission),
                job["elementInstanceKey"], parse_handover_input(values),
            )
        except CompletionEvidencePending as error:
            retry = completion_evidence_retry(error, job["retries"])
            if retry is not None:
                client.request("POST", route + "/failure", retry)
                return
            result = operator_recovery(result_key)
        except (ValueError, CamundaError, KeyError, TypeError) as error:
            if isinstance(error, CamundaError) and (
                error.status is None or error.status in {408, 429} or error.status >= 500
            ):
                retries = max(0, job["retries"] - 1)
                try:
                    client.request("POST", route + "/failure", {
                        "retries": retries, "retryBackOff": 2000, "errorMessage": str(error),
                    })
                    return
                except CamundaError:
                    raise error
            result = operator_recovery(result_key)
        else:
            result = handler(values, evidence)
    client.request("POST", route + "/completion", {"variables": result})
    print(f"{job['processInstanceKey']} {job_type}: completed", flush=True)


def operator_recovery(result_key):
    failure = {"route": "recover", "diagnosticCode": "operatorEvidenceUnavailable",
               "diagnosticMessage": "The native task submission and completing actor could not be verified."}
    if result_key == "bReview":
        failure.update(diagnosticCode="reviewerEvidenceUnavailable",
                       feedback="Repair the native review completion evidence before continuing.")
    return {result_key: failure}


def poll(client, handlers, stop, finished=None):
    while not stop.is_set():
        for job_type in handlers:
            if stop.is_set():
                break
            try:
                jobs = client.activate(job_type, worker="brfn-functionality-b", lease_ms=60_000)
                for job in jobs:
                    process_job(client, handlers, job)
            except CamundaError as error:
                print(f"{job_type}: {error}", file=sys.stderr, flush=True)
                stop.wait(1)
        if finished is not None and finished():
            return
        stop.wait(0.25)


def main():
    path = Path(os.environ.get("BRFN_DB_PATH", ".local/data/brfn-demo.sqlite"))
    if not str(os.environ.get("BRFN_DB_PATH", path)).strip():
        raise ValueError("BRFN_DB_PATH must not be blank.")
    if not path.is_absolute():
        path = DEMO / path
    client = Camunda()
    notification_policy = read_demo_policy()
    review_policy = read_review_policy()
    controls = read_simulation_controls()
    stop = Event()
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda *_: stop.set())
    with closing(CaseStore(path)) as store, closing(NotificationAdapter(path)) as adapter:
        handlers = build_handlers(store, adapter, notification_policy, review_policy, controls)
        print("B worker watching " + ", ".join(handlers), flush=True)
        poll(client, handlers, stop)


if __name__ == "__main__":
    main()
