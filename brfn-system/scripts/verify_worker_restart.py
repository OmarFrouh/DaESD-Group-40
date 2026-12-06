"""Exercise A and B across a B-worker restart on a dedicated local Camunda cluster.

Start a fresh Camunda 8 Run with brfn-system/runtime/camunda-local.yaml, then run
python3 -B brfn-system/scripts/verify_worker_restart.py --url http://127.0.0.1:18192/v2
The script deploys the models, drives native tasks, checks SQLite and prints its evidence file.
"""
import argparse
from contextlib import closing, contextmanager, nullcontext
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import time
from uuid import uuid4

DEMO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DEMO))
from camunda import Camunda
from run_demo import load_run, prepare, worker_env


def wait_for(label, read):
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        result = read()
        if result:
            return result
        time.sleep(0.3)
    raise RuntimeError("Timed out waiting for " + label)


def search(client, resource, **fields):
    return client.request("POST", f"/{resource}/search", {"filter": fields, "page": {"limit": 100}})["items"]


def variables(client, process, scope=None):
    result = {}
    for row in search(client, "variables", processInstanceKey=process, scopeKey=scope or process):
        value = client.request("GET", "/variables/" + row["variableKey"]) if row["isTruncated"] else row
        result[row["name"]] = json.loads(value["value"])
    return result


@contextmanager
def worker(script, args, env, folder, label):
    with (folder / (label + ".log")).open("w") as log:
        process = subprocess.Popen([sys.executable, "-B", str(DEMO / script), *args], cwd=DEMO,
                                   env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            yield process
        finally:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=20)


def submit(client, process, element, values):
    task = wait_for(element, lambda: client.task(process, element, "CREATED"))
    path = "/user-tasks/" + task["userTaskKey"]
    client.request("POST", path + "/assignment", {"assignee": "demo", "allowOverride": False})
    client.request("POST", path + "/completion", {"variables": values})
    print(f"Completed {element} ({task['userTaskKey']})", flush=True)
    return task


def scenario(client, definitions, db, env, folder, supervised, recover_blank_questions):
    a = client.request("POST", "/process-instances", {"processDefinitionKey": definitions["BRFN_FunctionalityA"]})["processInstanceKey"]
    report = "RESTART-" + uuid4().hex[:10]
    submit(client, a, "RegisterReport", dict(reportId=report, reporterRole="administrator", concern="Fictional packaging defect.",
                                              productReference="PROD-01", supportingEvidence="Fictional batch inspection."))
    question = "Confirm the seal defect."
    submit(client, a, "EvidenceReview", dict(requestNeeded=True, waitForProducer=True, handoverNow=False,
                                             customerImpactPossible=False,
                                             requestedQuestions="" if recover_blank_questions else question))
    if recover_blank_questions:
        submit(client, a, "RecoverRequest", dict(
            correctedRequestedQuestions=question, recoveryNote="Supplied missing producer questions.",
        ))

    wait_for("producer reply subscription", lambda: client.task(a, "ReviewProducerWait", "CREATED"))
    assert db.execute("SELECT questions FROM evidence_requests WHERE status = 'sent'").fetchone() == (question,)
    subprocess.run([sys.executable, "-B", str(DEMO / "run_demo.py"), "reply",
                    "--run-dir", str(folder), report], env=env, check=True)
    submit(client, a, "Assess", dict(riskFinding="confirmed", customerImpactPossible=True,
                                     findings="Producer confirmed the fictional packaging defect.", investigationCompleted=False))
    submit(client, a, "ApproveRestriction", dict(suspensionApproved=True, approvedProductId="PROD-01",
                                                 restrictionReason="Pause sales during the warning."))
    child, = wait_for("called B process", lambda: search(client, "process-instances", parentProcessInstanceKey=a))
    b = child["processInstanceKey"]
    assert child["processDefinitionKey"] == definitions["BRFN_FunctionalityB"]
    first_b = None
    new_b = None
    if supervised:
        def worker_pid():
            manifest = folder / "workers.json"
            return json.loads(manifest.read_text())["workers"].get("B") if manifest.exists() else None

        first_b = wait_for("supervised B worker", worker_pid)
    with nullcontext() if supervised else worker("b/workers/run_b_workers.py", [], env, folder, "b-before-restart"):
        prepare = wait_for("B preparation", lambda: client.task(b, "PrepareCommunication", "CREATED"))
        fields = wait_for("preparation targets", lambda: variables(client, b, prepare["elementInstanceKey"]))
        assert fields["recipientCount"] == 2 and fields["targetOrderRefs"] == "ORD-01, ORD-02, ORD-03"
    if supervised:
        # Freeze B before submission, then kill it once the native task has handed off.
        os.kill(first_b, signal.SIGSTOP)
    # The operator completes the native task while B is offline. Its service job waits for a worker.
    prepared = submit(client, b, "PrepareCommunication", dict(messageSummary="Set the affected product aside and await further advice.",
                                                              notificationChannel="email"))
    assert prepared["userTaskKey"] == prepare["userTaskKey"]
    pending, = wait_for("queued send service", lambda: search(client, "element-instances", processInstanceKey=b,
                                                               elementId="SendAndRecord", state="ACTIVE"))
    incident, revision, state = db.execute("SELECT incident_id, revision, state FROM incidents").fetchone()
    assert state == "open"
    assert db.execute("SELECT count(*) FROM notification_operations").fetchone()[0] == 0
    assert db.execute("SELECT count(*) FROM notification_attempts").fetchone()[0] == 0
    print("B stopped. The same child is waiting at SendAndRecord with zero attempts.", flush=True)
    if supervised:
        os.kill(first_b, signal.SIGKILL)
        new_b = wait_for("supervisor to replace B", lambda: (pid if (pid := worker_pid()) != first_b else None))
    with nullcontext() if supervised else worker("b/workers/run_b_workers.py", [], env, folder, "b-after-restart"):
        review_task = submit(client, b, "AuthorisedReview", dict(reviewDecision="closed", requestedWork=None,
                                                                 reviewReason="Suspension and both simulated acceptances verified."))
        wait_for("completed A", lambda: client.request("GET", "/process-instances/" + a)["state"] == "COMPLETED")
    av = wait_for("A closure verification", lambda: (v if (v := variables(client, a)).get("closureVerified") is True else None))
    bv = variables(client, b)
    assert client.request("GET", "/process-instances/" + b)["state"] == "COMPLETED"
    assert av["incidentId"] == bv["incidentId"] == incident
    assert len(search(client, "process-instances", parentProcessInstanceKey=a)) == 1
    assert search(client, "element-instances", processInstanceKey=a, elementId="NotifyReporter", state="COMPLETED")
    assert search(client, "element-instances", processInstanceKey=a, elementId="ClosedReported", state="COMPLETED")
    assert av["reporterOutcome"] == "closedAfterCustomerCommunication"
    messages = dict(db.execute("SELECT purpose, message_id FROM a_outbound_messages WHERE incident_id = ?", (incident,)))
    assert set(messages) == {"reporterOutcome", "producerSuspensionNotice"}
    assert messages["reporterOutcome"] == av["reporterOutcomeRef"]
    assert search(client, "element-instances", processInstanceKey=b, elementInstanceKey=pending["elementInstanceKey"], state="COMPLETED")
    attempts = [json.loads(row[0]) for row in db.execute("SELECT data_json FROM notification_attempts ORDER BY record_id")]
    attempt_map = {r["customerId"]: sorted(r["orderIds"]) for r in attempts}
    assert len(attempts) == 2 and attempt_map == {"CUS-01": ["ORD-01", "ORD-02"], "CUS-02": ["ORD-03"]}
    assert all(r["status"] == "accepted" for r in attempts)
    operations = db.execute("SELECT operation_id FROM notification_operations WHERE state='terminal'").fetchall()
    assert len(operations) == 2 and {r[0] for r in operations} == {r["operationId"] for r in attempts}
    assert db.execute("SELECT count(*) FROM notification_operations").fetchone()[0] == 2
    (review_id, review_revision, data), = db.execute("SELECT record_id, revision, data_json FROM case_records WHERE kind='reviewDecision'")
    review = json.loads(data)
    assert review["operatorCompletion"]["userTaskKey"] == review_task["userTaskKey"] and review["reviewerId"] == "demo"
    assert av["verifiedReviewId"] == bv["bResult"]["authorisedReviewId"] == review_id
    assert av["returnedRevision"] == bv["incidentRevision"] == review_revision
    assert db.execute("SELECT revision, state FROM incidents WHERE incident_id=?", (incident,)).fetchone() == (review_revision + 1, "closed")
    assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",) and not db.execute("PRAGMA foreign_key_check").fetchall()
    return dict(result="passed", originalWorkerPid=first_b, replacementWorkerPid=new_b, aProcessInstance=a, bProcessInstance=b, incidentId=incident, offlineRevision=revision,
                queuedSendElementInstance=pending["elementInstanceKey"], attemptsWhileOffline=0, acceptedAttempts=attempt_map,
                terminalOperations=len(operations), reviewId=review_id, reviewer=review["reviewerId"],
                reviewTask=review_task["userTaskKey"], reviewRevision=review_revision, closureVerified=True, closedRevision=review_revision + 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Dedicated local Camunda REST address, including /v2.")
    parser.add_argument("--supervised", action="store_true", help="On POSIX, suspend then kill B and check that the supervisor replaces it.")
    parser.add_argument("--recover-blank-questions", action="store_true",
                        help="Bypass the form validator and check A can recover a blank producer question.")
    args = parser.parse_args()
    if args.supervised and not hasattr(signal, "SIGSTOP"):
        parser.error("The supervised fault injection requires POSIX signals.")
    client = Camunda(args.url)
    if any(search(client, "process-instances", processDefinitionId="BRFN_Functionality" + side, state="ACTIVE") for side in ("A", "B")):
        parser.error("Use a dedicated Camunda instance with no active cases.")
    folder = DEMO / ".local" / ("restart-check-" + uuid4().hex[:10])
    folder.mkdir(parents=True)
    print("Evidence directory:", folder, flush=True)
    prepare(folder, client.url)
    config = load_run(folder)
    definitions = config["definitions"]
    env = worker_env(folder, config) | {"BRFN_NOTIFICATION_SCENARIO": "accept-all",
                                         "BRFN_NOTIFICATION_POLICY_PATH": "runtime/notification-accepted-demo.json",
                                         "BRFN_REVIEW_POLICY_PATH": "runtime/review-accepted-demo.json"}
    supervisor = worker("run_demo.py", ["workers", "--run-dir", str(folder)], env, folder, "supervisor")
    direct = worker("a/workers/run_a_worker.py", ["--definition-key", definitions["BRFN_FunctionalityA"]], env, folder, "a")
    with closing(sqlite3.connect(folder / "brfn-demo.sqlite")) as db, (supervisor if args.supervised else direct):
        result = scenario(client, definitions, db, env, folder, args.supervised, args.recover_blank_questions)
    (folder / "evidence.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
