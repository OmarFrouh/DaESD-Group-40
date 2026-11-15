"""Run the Functionality A worker against the local Camunda REST API."""

import argparse
import base64
import json
import os
import sqlite3
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from functionality_a import AWorker, InvalidDecision
from init_a_storage import APPLICATION_ID, SHARED_VERSION


DEFAULT_URL = "http://127.0.0.1:8080/v2"


class CamundaError(RuntimeError):
    def __init__(self, status, body):
        super().__init__(f"Camunda HTTP {status}: {body}")
        self.status = status


class Camunda:
    def __init__(self, url):
        self.url = url.rstrip("/")
        target = urlsplit(self.url)
        if (target.scheme not in {"http", "https"} or target.hostname not in {"127.0.0.1", "::1", "localhost"}
            or target.username is not None or target.query or target.fragment):
            raise ValueError("Use a loopback Camunda URL without embedded credentials.")
        self.headers = {"Content-Type": "application/json"}
        if os.environ.get("CAMUNDA_AUTH_STRATEGY") == "BASIC":
            username = os.environ.get("CAMUNDA_BASIC_AUTH_USERNAME", "demo")
            password = os.environ.get("CAMUNDA_BASIC_AUTH_PASSWORD", "demo")
            credential = base64.b64encode(f"{username}:{password}".encode()).decode()
            self.headers["Authorization"] = f"Basic {credential}"

    def request(self, route, payload=None, method=None):
        body = None if payload is None else json.dumps(payload).encode()
        request = Request(self.url + route, data=body, method=method, headers=self.headers)
        try:
            with urlopen(request, timeout=12) as response:
                content = response.read()
                return json.loads(content) if content else None
        except HTTPError as error:
            raise CamundaError(error.code, error.read().decode()) from error

    def activate(self, job_type):
        result = self.request("/jobs/activation", {
            "type": job_type, "worker": "brfn-functionality-a", "timeout": 10000,
            "maxJobsToActivate": 1, "requestTimeout": 250,
        })
        return result.get("jobs", [])

    def task(self, process_key, element_id, state):
        result = self.request("/user-tasks/search", {"filter": {
            "processInstanceKey": process_key, "elementId": element_id, "state": state,
        }, "sort": [{"field": "completionDate", "order": "DESC"}]})
        return next(iter(result["items"]), None)

    def completion_actor(self, task):
        scope = {name: task[name] for name in ("processInstanceKey", "elementInstanceKey", "userTaskKey")}
        result = self.request("/audit-logs/search", {"filter": scope | {
            "entityType": "USER_TASK", "operationType": "COMPLETE", "result": "SUCCESS",
        }, "page": {"limit": 2}})
        if result["page"]["hasMoreTotalItems"] or len(result["items"]) != 1:
            return None
        entry = result["items"][0]
        if (all(entry.get(name) == key for name, key in scope.items()) and
            entry.get("entityType") == "USER_TASK" and entry.get("operationType") == "COMPLETE" and
            entry.get("category") == "USER_TASKS" and entry.get("result") == "SUCCESS" and
            entry.get("actorType") == "USER"):
            return entry.get("actorId")
        return None


STORAGE_JOBS = {
    "brfn-incident-open", "brfn-evidence-request-save", "brfn-evidence-response-save",
    "brfn-evidence-gaps-save", "brfn-incident-save-assessment",
    "brfn-followup-decision-save", "brfn-incident-load-return",
}


def complete_job(client, worker, job):
    job_type = job["type"]
    key = str(job["jobKey"])
    process_key = str(job["processInstanceKey"])
    values = job["variables"]
    route = f"/jobs/{key}"
    staff_task = {
        "brfn-listing-suspend": ("ApproveRestriction", "approvedBy"),
        "brfn-incident-early-review-save": ("DecideEarlyClosure", "reviewedBy"),
        "brfn-followup-decision-save": ("ReviewFollowUp", "followUpAuthor"),
    }.get(job_type)
    if job_type in {"brfn-incident-verify-b-outcome", "brfn-incident-load-return"}:
        # These names come only from the completed user task, never from the process payload.
        values = values | {"reviewedBy": None}
        if job_type == "brfn-incident-verify-b-outcome" and values.get("correctedBReference"):
            staff_task = ("ResolveBContract", "reviewedBy")
        if job_type == "brfn-incident-load-return" and values.get("correctedReloadReference"):
            staff_task = ("RecoverReload", "reviewedBy")
    if staff_task:
        element_id, field = staff_task
        actor = None
        for _ in range(8):
            task = client.task(process_key, element_id, "COMPLETED")
            if job_type == "brfn-followup-decision-save":
                recovery = client.task(process_key, "RecoverFollowUpDecision", "COMPLETED")
                if recovery and (not task or recovery["completionDate"] > task["completionDate"]):
                    task = recovery
            if task:
                if "Authorization" in client.headers:
                    actor = client.completion_actor(task)
                if actor:
                    break
            time.sleep(0.25)
        if not actor:
            client.request(route + "/failure", {
                "retries": max(0, job["retries"] - 1), "retryBackOff": 1000,
                "errorMessage": "Waiting for the authenticated staff task completion",
            })
            return
        values = values | {field: actor}

    try:
        result = worker.handle(job_type, values, key, process_key)
    except (InvalidDecision, sqlite3.Error) as error:
        code = None
        variables = {"recoveryError": str(error)}
        if job_type in worker.read_only and isinstance(error, sqlite3.Error):
            code = "LOOKUP_UNAVAILABLE"
            stage = job_type.removeprefix("brfn-").removesuffix("-lookup")
            variables.update(failedLookupStage=stage, orderLookupStatus="failed" if stage == "order" else "notRun")
        elif job_type in STORAGE_JOBS:
            code = "STORAGE_UNAVAILABLE"
        elif job_type == "brfn-producer-request-send":
            code = "PRODUCER_REQUEST_FAILED"
            variables["producerRequestStatus"] = "failed"
        elif job_type == "brfn-listing-suspend":
            code = "RESTRICTION_FAILED"
            variables["restrictionFailed"] = True
        if code:
            client.request(route + "/error", {"errorCode": code, "errorMessage": str(error), "variables": variables})
        else:
            retries = max(0, job["retries"] - 1) if isinstance(error, sqlite3.Error) else 0
            client.request(route + "/failure", {
                "retries": retries, "retryBackOff": 500, "errorMessage": str(error),
            })
        print(f"{process_key} {job_type}: {error}", flush=True)
        return

    client.request(route + "/completion", {"variables": result})
    print(f"{process_key} {job_type}: completed", flush=True)


def open_database(path):
    db = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, isolation_level=None, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    if (db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID
        or db.execute("PRAGMA user_version").fetchone()[0] != SHARED_VERSION
        or not db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'a_incident_processes'").fetchone()):
        db.close()
        raise ValueError("Set BRFN_DB_PATH to the shared SQLite v2 database with A's tables installed.")
    return db


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--definition-key", required=True, help="Functionality A deployment to process")
    parser.add_argument("--url", default=os.environ.get("CAMUNDA_REST_ADDRESS", DEFAULT_URL))
    parser.add_argument("--b-process-id", default="BRFN_FunctionalityB")
    parser.add_argument("--early-closure-policy", choices=("pending", "reviewInA", "reviewInB"), default="pending")
    args = parser.parse_args()
    if not os.environ.get("BRFN_DB_PATH"):
        parser.error("Set BRFN_DB_PATH to the initialized SQLite file")
    if os.environ.get("CAMUNDA_AUTH_STRATEGY") != "BASIC":
        parser.error("Set CAMUNDA_AUTH_STRATEGY=BASIC to verify authenticated staff task completion")

    client = Camunda(args.url)
    db = open_database(Path(os.environ["BRFN_DB_PATH"]).resolve())
    worker = AWorker(db, args.b_process_id, args.early_closure_policy)
    print(f"A worker watching definition {args.definition_key}", flush=True)
    try:
        while True:
            for job_type in worker.handlers:
                try:
                    for job in client.activate(job_type):
                        if str(job["processDefinitionKey"]) == args.definition_key:
                            complete_job(client, worker, job)
                except (CamundaError, URLError, TimeoutError) as error:
                    print(f"{job_type}: {error}", flush=True)
                    time.sleep(1)
            time.sleep(0.25)
    except KeyboardInterrupt:
        pass
    finally:
        db.close()


if __name__ == "__main__":
    main()
