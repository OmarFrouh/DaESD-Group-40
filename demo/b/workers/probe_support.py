"""Run isolated native process instances and collect their indexed state."""
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from uuid import uuid4

DEMO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DEMO))

from indexed_read import read_after_indexing
from database_cli import create_demo_database
from storage import CaseStore
from notification_adapter import NotificationAdapter
from notification_policy import read_demo_policy
from review_policy import read_review_policy

MODEL_ID = "BRFN_FunctionalityB"
MODEL = DEMO.parent / "models" / "operational-b.bpmn"
FORMS = sorted((DEMO / "b/forms").glob("*.form"))
JOBS = dict(LoadIncident="brfn-b-load-incident", AssessCommunication="brfn-b-assess-communication",
            RecordNoRecipients="brfn-b-record-no-recipients", SendAndRecord="brfn-b-send-and-record",
            RecordFollowUp="brfn-b-record-follow-up", AssembleReview="brfn-b-assemble-review",
            ValidateAndSaveReview="brfn-b-save-review")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def local_policies(accepted=False):
    suffix = "accepted-demo" if accepted else "demo"
    return (read_demo_policy({"BRFN_NOTIFICATION_POLICY_PATH": f"runtime/notification-{suffix}.json"}),
            read_review_policy({"BRFN_REVIEW_POLICY_PATH": f"runtime/review-{suffix}.json"}))


def deploy(client, files):
    from run_demo import deploy_resources
    return deploy_resources(client.url, files)


def resources():
    manifest = DEMO / "b/operational-sources.json"
    expected = { (manifest.parent / f["path"]).resolve(): f.get("currentSha256", f["sha256"])
                 for group in json.loads(manifest.read_text(encoding="utf-8"))["sources"] for f in group["files"]}
    result = {}
    for path in [MODEL, *FORMS]:
        data = path.read_bytes()
        require(hashlib.sha256(data).hexdigest() == expected.get(path.resolve()), f"Unexpected resource digest: {path}")
        result[path.name] = data
    require(len(FORMS) == 3, "Expected three B Forms.")
    return result


def variables(client, instance, scope):
    response = client.request("POST", "/variables/search", {"filter": dict(processInstanceKey=instance,scopeKey=scope), "page":{"limit":100}})
    require(not response.get("page",{}).get("hasMoreTotalItems"), "Variable search was truncated.")
    fields = {}
    for row in response["items"]:
        if row.get("isTruncated"):
            row = client.request("GET", f"/variables/{row['variableKey']}")
        fields[row["name"]] = json.loads(row["value"])
    return fields


def poll(read, label, pump=None, timeout=45):
    deadline = time.monotonic() + timeout
    while True:
        value = read()
        if value is not None:
            return value
        if time.monotonic() >= deadline:
            raise TimeoutError("Timed out waiting for " + label)
        if pump:
            pump()
        time.sleep(.15)


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
    temp.replace(path)


class NativeProbe:
    def __init__(self, client, group, scenario, run_id, directory, profile):
        self.client, self.group, self.scenario = client, group, scenario
        self.process_id = f"BRFN_{group}Probe_{run_id}_{scenario.replace('-', '_')}"
        self.types = {task:f"brfn-{group}-{run_id}-{scenario}-{task}" for task in JOBS}
        self.path = directory/scenario/"brfn-demo.sqlite"
        create_demo_database(self.path, profile)
        self.store = CaseStore(self.path)
        self.adapter = NotificationAdapter(self.path)
        self.incident = json.loads((DEMO / "b/examples/handover-inputs" / f"{profile}.json").read_text(encoding="utf-8"))["incidentId"]
        self.profile, self.instances, self.completed, self.observations = profile, [], [], []
        self.controls = {}
        self.notification, self.review_policy = local_policies(group == "feedback")
        self.mode = None

    def configure(self, mode):
        from run_b_workers import build_handlers
        self.mode = mode
        self.handlers = build_handlers(self.store, self.adapter, self.notification, self.review_policy, self.controls)
        self.tasks = list(JOBS)[:{"communication":3,"notifications":5,"all":7}[mode]]

    def deploy(self):
        files = resources()
        model = files.pop(MODEL.name).decode().replace(MODEL_ID, self.process_id)
        for task, name in JOBS.items():
            model = model.replace(name,self.types[task])
        deploy(self.client,{self.process_id+".bpmn":model.encode(),**files})

    def start(self, mode=None):
        caller = self.store.get_incident(self.incident)
        payload = {k:caller[k] for k in ("incidentId","incidentRevision","handover","handoverMode")}
        if mode:
            payload["handoverMode"] = mode
        result = self.client.request("POST","/process-instances",dict(processDefinitionId=self.process_id,variables=payload))
        self.instance = result["processInstanceKey"]
        self.instances.append(self.instance)
        return self.instance

    def pump(self):
        from run_b_workers import process_job
        for task in self.tasks:
            jobs = self.client.activate(self.types[task], worker="brfn-native-probe",lease_ms=60000)
            for job in jobs:
                require(job["processInstanceKey"] in self.instances, "Unexpected process instance in isolated subscription.")
                process_job(self.client,self.handlers,job,JOBS[task])

    def task(self, element):
        def read():
            response = self.client.request("POST","/user-tasks/search",{"filter":dict(processInstanceKey=self.instance,elementId=element,state="CREATED"),"page":{"limit":100}})
            return next((t for t in response["items"] if t["userTaskKey"] not in self.completed),None)
        return poll(read,element,self.pump)

    def fields(self, task=None, required=None):
        scope = task["elementInstanceKey"] if task else self.instance
        def read():
            result = variables(self.client,self.instance,scope)
            return result if required is None or required in result else None
        return poll(read, "mapped Form variables")

    def complete(self, task, fields):
        path = f"/user-tasks/{task['userTaskKey']}"
        self.client.request("POST",path+"/assignment",dict(assignee=os.environ.get("CAMUNDA_BASIC_AUTH_USERNAME","demo")))
        self.client.request("POST",path+"/completion",dict(variables=fields))
        self.completed.append(task["userTaskKey"])

    def form(self, element, submission, field):
        task=self.task(element)
        display=self.fields(task,field)
        self.observations.append(dict(stage=element,instance=self.instance,taskKey=task["userTaskKey"],fields=display))
        self.complete(task,submission)
        return display

    def checkpoint(self, element):
        def read():
            return next(iter(self.client.activate(self.types[element],worker="brfn-probe-checkpoint",lease_ms=10000)),None)
        job=poll(read, element, self.pump)
        require(job["processInstanceKey"]==self.instance,"Unexpected checkpoint instance.")
        return job["variables"]

    def outcome(self, action):
        def read():
            state=read_after_indexing(lambda:self.client.request("GET",f"/process-instances/{self.instance}"))
            if state["state"]=="COMPLETED":
                data=self.fields()
                if data.get("bResult",{}).get("action")==action:
                    return data
            return None
        result=poll(read,"published result "+action,self.pump)
        self.observations.append(dict(stage="published",instance=self.instance,bResult=result["bResult"],incidentRevision=result["incidentRevision"]))
        return result

    def report(self):
        case=self.store.read_case(self.incident)
        require(case["incident"]["state"]=="open","Only A can close the saved case.")
        for r in case["records"]:
            if r["kind"]=="reviewDecision":
                evidence=r["data"]["operatorCompletion"]
                require(evidence["actorId"]==os.environ.get("CAMUNDA_BASIC_AUTH_USERNAME","demo") and evidence["userTaskKey"] in self.completed,
                        "Saved decision lacks its completing user-task occurrence.")
        return dict(scenario=self.scenario,processId=self.process_id,instances=self.instances,databasePath=str(self.path),
                    completedTaskKeys=self.completed,observations=self.observations,caseRevision=case["incident"]["incidentRevision"],caseState="open",result="passed")

    def close(self):
        try:
            for key in self.instances:
                state=read_after_indexing(lambda:self.client.request("GET",f"/process-instances/{key}"))
                if state["state"]=="ACTIVE":
                    self.client.request("POST",f"/process-instances/{key}/cancellation",{})
        finally:
            self.adapter.close()
            self.store.close()
