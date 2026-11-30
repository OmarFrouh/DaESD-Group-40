"""Run B alone with fictional data and complete its forms in Tasklist."""

import argparse
import json
import os
import signal
from contextlib import closing
from threading import Event
from uuid import UUID, uuid4

from database_cli import create_demo_database
from indexed_read import is_missing
from notification_adapter import NotificationAdapter
from notification_policy import read_demo_policy, read_simulation_controls
from probe_support import DEMO, deploy, resources, save_json, variables
from review_policy import assert_matching_policies, read_review_policy
from run_b_workers import Camunda, build_handlers, poll as run_jobs
from storage import CaseStore

PROCESS_ID = "BRFN_FunctionalityB"
PROFILES = ("confirmed", "no-matches")


def run_id(value):
    try:
        return UUID(value).hex
    except ValueError as error:
        raise argparse.ArgumentTypeError("Expected a standalone run ID.") from error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for profile in PROFILES:
        commands.add_parser(profile)
    commands.add_parser("resume").add_argument("run_id", type=run_id)
    args = parser.parse_args()
    resume = args.command == "resume"
    identifier = args.run_id if resume else uuid4().hex
    folder = DEMO / ".local" / "step7-runs" / identifier
    report_path = folder / "run.json"
    database = folder / "brfn-demo.sqlite"
    client = Camunda()
    notification = read_demo_policy()
    review = read_review_policy()
    assert_matching_policies(notification, review)
    controls = read_simulation_controls()
    config = {"url": client.url, "notificationPolicy": notification, "reviewPolicy": review, "controls": controls}
    report = json.loads(report_path.read_text(encoding="utf-8")) if resume else {"profile": args.command, "config": config}
    if report["config"] != config:
        parser.error("Resume with the original endpoint, policies and simulator scenario.")
    active = client.request("POST", "/process-instances/search", {
        "filter": {"processDefinitionId": PROCESS_ID, "state": "ACTIVE"}, "page": {"limit": 100},
    })
    instance = report.get("instance")
    if active["page"]["hasMoreTotalItems"] or any(row["processInstanceKey"] != instance for row in active["items"]):
        parser.error("Another B instance is active. Resume it with its original database.")
    profile = report["profile"]
    case_input = json.loads((DEMO / "b/examples/handover-inputs" / f"{profile}.json").read_text(encoding="utf-8"))
    if not resume:
        create_demo_database(database, profile)
        entries = deploy(client, resources())["deployments"]
        definition, = (row["processDefinition"] for row in entries if row.get("processDefinition"))
        if definition["processDefinitionId"] != PROCESS_ID or sum(bool(row.get("form")) for row in entries) != 3:
            raise ValueError("Expected Operational B and its three forms.")
        instance = client.request("POST", "/process-instances", {
            "processDefinitionKey": definition["processDefinitionKey"], "variables": case_input,
        })["processInstanceKey"]
        report.update(instance=instance, status="waitingForHumanTasks")
        save_json(report_path, report)
    print(f"Run ID: {identifier}\nB instance: {instance}\nComplete its forms in Tasklist.", flush=True)
    stop = Event()

    def check_completion():
        if stop.is_set():
            return True
        try:
            process = client.request("GET", "/process-instances/" + instance)
        except Exception as error:
            if is_missing(error):
                return False
            raise
        if process["state"] == "ACTIVE":
            return False
        if process["state"] != "COMPLETED":
            raise RuntimeError("B did not complete normally.")
        current = variables(client, instance, instance)
        if not current.get("bResult"):
            return False
        outcome = current["bResult"]
        incident = case_input["incidentId"]
        snapshot = store.read_case(incident)
        revision = current["incidentRevision"]
        reference = outcome.get("authorisedReviewId") if outcome["action"] == "closed" else outcome.get("furtherWorkRef")
        if (outcome["incidentId"] != incident or snapshot["incident"]["state"] != "open"
                or snapshot["incident"]["incidentRevision"] != revision
                or not any(row["recordId"] == reference and row["revision"] == revision for row in snapshot["records"])):
            raise RuntimeError("B returned a result that does not match the saved case.")
        report.update(status="completedAndVerified", variables=current)
        return True

    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, lambda *_: stop.set())
    with closing(CaseStore(database)) as store, closing(NotificationAdapter(database)) as adapter:
        handlers = build_handlers(store, adapter, notification, review, controls)
        try:
            run_jobs(client, handlers, stop, finished=check_completion)
        except Exception as error:
            report.update(status="failedOpenCasePreserved", error=str(error))
            raise
        finally:
            if report["status"] == "waitingForHumanTasks":
                report["status"] = "interruptedOpenCasePreserved"
            save_json(report_path, report)


if __name__ == "__main__":
    main()
