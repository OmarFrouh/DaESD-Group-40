"""Run native, isolated B diagnostics against local Camunda."""
import argparse
import json
import os
import sys
from uuid import uuid4

from communication_data import concern_key
from notification_policy import read_simulation_controls
from probe_support import DEMO, NativeProbe, poll, require, save_json
from camunda import Camunda
from reviewer_evidence import CompletionEvidencePending, read_trusted_completion

SCENARIOS = {
    "communication": ["confirmed","undetermined","no-matches","lookup-failed","lookup-not-run","review-only","mixed-history"],
    "notifications": ["accept-all","mixed","two-failures","unavailable-second","interrupt-first","unknown-first","suspected"],
    "review": ["zero-closure","contact-closure","blocked-correction","communication-loop","both-revisit","denied-reviewer","stale-review"],
    "feedback": ["accepted-closure","mixed-unresolved","targeted-unchanged","targeted-changed"],
}
DIRECTORIES = {"communication":"step4-probes","notifications":"step5-probes","review":"step6-probes","feedback":"feedback-probes"}
BOTH_WORK = "Investigation: Recheck producer findings.\nCommunication: Send revised advice.\nRecipients: CUS-02"


def profile(group, scenario):
    if group == "communication":
        return "confirmed" if scenario=="mixed-history" else scenario
    if group == "review":
        return "no-matches" if scenario in ("zero-closure","denied-reviewer","stale-review") else "review-only"
    return "undetermined" if scenario=="suspected" else "confirmed"


def seed_mixed(probe):
    caller=probe.store.get_incident(probe.incident)
    ref="FICTIONAL-PROBE-RESULTS"
    records=[dict(recordId=ref,kind="notificationResults",data=dict(fictionalSeed=True,productId=caller["handover"]["productId"]))]
    for i,status in enumerate(["accepted","failed"]):
        records.append(dict(recordId=f"FICTIONAL-ATTEMPT-{i}",kind="notificationAttempt",data=dict(fictionalSeed=True,customerId=f"CUS-0{i+1}",
            orderIds=["ORD-03"] if i else ["ORD-01","ORD-02"],operationId=f"FICTIONAL-OP-{i}",concernKey=concern_key(caller["handover"]),
            status=status,reason="Fictional rejected mailbox." if i else None),links=[dict(targetRecordId=ref,relation="notificationResults")]))
    probe.store.save_change(dict(incidentId=probe.incident,expectedRevision=3,owner="B",operationId="fictional-probe-prior",changeKind="fictionalProbeHistory",
                                handover={**caller["handover"],"notificationResultsRef":ref},records=records))


def communication(probe):
    scenario=probe.scenario
    if scenario=="mixed-history":
        seed_mixed(probe)
    probe.configure("communication")
    probe.start("reviewOnly" if scenario=="mixed-history" else None)
    if scenario in ("no-matches","review-only"):
        fields=probe.checkpoint("AssembleReview")
        if scenario=="no-matches":
            require(fields["incidentRevision"]==4 and fields["bZero"]["status"]=="saved" and not probe.store.list_records(probe.incident,"notificationAttempt"),"Zero result did not persist.")
        else:
            plan=fields["bPlan"]
            require(plan["route"]=="review" and plan["communicationChecked"] and not plan["communicationComplete"] and plan["targets"]==[],"Invalid review-only assessment.")
        probe.observations.append(dict(stage="AssembleReview",fields=fields))
    else:
        element="RecoverOpenCase" if scenario.startswith("lookup-") else "FollowUpContact" if scenario=="mixed-history" else "PrepareCommunication"
        task=probe.task(element)
        fields=probe.fields(task,"incidentId") if element!="RecoverOpenCase" else {}
        if element=="PrepareCommunication":
            require(fields["recipientCount"]==2 and fields["targetOrderRefs"]=="ORD-01, ORD-02, ORD-03" and fields["messageSummary"] is None
                    and fields["concernStatus"]==("Confirmed concern" if scenario=="confirmed" else "Suspected concern"),"Incorrect preparation Form.")
        elif element=="FollowUpContact":
            require(fields["recipientRef"]=="CUS-02" and fields["priorAttemptRef"]=="FICTIONAL-ATTEMPT-1","Incorrect failed customer Form.")
        probe.observations.append(dict(stage=element,taskKey=task["userTaskKey"],fields=fields))


def prepare(probe, summary="Follow the updated fictional product concern advice."):
    return probe.form("PrepareCommunication",dict(messageSummary=summary,notificationChannel="email"),"recipientCount")


def follow(probe, customer="CUS-02", action="escalate", outcome="noContact"):
    fields=probe.form("FollowUpContact",dict(followUpAction=action,followUpOutcome=outcome,followUpReason="Fictional contact remains unresolved.",
                                            followUpEvidenceRef=None),"recipientRef")
    require(fields["recipientRef"]==customer,"Follow-up targeted a different recipient.")


def notifications(probe):
    scenario=probe.scenario
    if scenario=="two-failures":
        probe.controls.update({"CUS-01":"failed","CUS-02":"failed"})
    elif scenario!="suspected":
        probe.controls.update(read_simulation_controls({"BRFN_NOTIFICATION_SCENARIO":scenario}))
    probe.configure("notifications")
    probe.start()
    summary=("This fictional concern is not yet confirmed; please keep the product aside." if scenario=="suspected" else
             ("Please keep this fictional product aside and follow the operator instructions. "*(12 if scenario=="accept-all" else 1)).strip())
    prepare(probe,summary)
    if scenario in ("unavailable-second","interrupt-first","unknown-first"):
        task=probe.task("RecoverOpenCase")
        snapshot=probe.store.read_case(probe.incident)
        attempts=probe.store.list_records(probe.incident,"notificationAttempt")
        require(len(attempts)==(1 if scenario=="unavailable-second" else 0),"Unexpected attempt count before recovery.")
        probe.observations.append(dict(stage="recovery",caseRevision=snapshot["incident"]["incidentRevision"],businessAttempts=len(attempts),operations=snapshot["journal"]))
        if scenario=="unknown-first":
            ids=probe.adapter.unresolved(probe.incident)
            require(len(ids)==1,"Expected an unknown simulated operation.")
            probe.adapter.reconcile(ids[0],"accepted",dict(explanation="Explicit fictional simulator resolution by the diagnostic harness."))
        probe.controls.clear()
        probe.complete(task,{})
        prepare(probe,summary)
    if scenario=="two-failures":
        follow(probe,"CUS-01","escalate","pending")
    if scenario in ("two-failures","mixed"):
        follow(probe,action="manualContact")
    fields=probe.checkpoint("AssembleReview")
    revision={"mixed":8,"two-failures":9}.get(scenario,7)
    snapshot=probe.store.read_case(probe.incident)
    require(fields["incidentRevision"]==snapshot["incident"]["incidentRevision"]==revision,"Unexpected checkpoint revision.")
    attempts=probe.store.list_records(probe.incident,"notificationAttempt")
    require(len(attempts)==2 and all(r["data"]["operatorCompletion"]["actorId"]==os.getenv("CAMUNDA_BASIC_AUTH_USERNAME","demo") for r in attempts),"Missing operator-attributed attempts.")
    require(len(snapshot["journal"])==2 and all(j["state"]=="terminal" for j in snapshot["journal"]),"Unresolved simulated operations.")
    require(not probe.adapter.db.execute("PRAGMA foreign_key_check").fetchall(),"Broken journal record references.")
    probe.observations.append(dict(stage="AssembleReview",incidentRevision=revision,attempts=attempts,journal=snapshot["journal"],
        followUps=probe.store.list_records(probe.incident,"followUp"),outstandingActions=snapshot["incident"]["handover"]["outstandingActions"]))


def review_form(probe, decision, work=None):
    return probe.form("AuthorisedReview",dict(reviewDecision=decision,reviewReason="Local rehearsal review of saved evidence.",requestedWork=work),"contactOutcomes")


def seed_contact(probe):
    records=[]
    for a in probe.store.list_records(probe.incident,"notificationAttempt"):
        ref="FICTIONAL-CONTACT-"+a["recordId"]
        data={k:a["data"][k] for k in ("customerId","concernKey","orderIds")}
        records.extend([dict(recordId=ref,kind="followUp",data=dict(**data,fictionalSeed=True,evidenceType="customerContact")),
                        dict(recordId="FICTIONAL-FOLLOW-"+a["recordId"],kind="followUp",data=dict(fictionalSeed=True,customerId=data["customerId"],
                        followUpAction="manualContact",followUpOutcome="contactEvidenced",followUpEvidenceRef=ref),
                        links=[dict(targetRecordId=a["recordId"],relation="priorAttempt"),dict(targetRecordId=ref,relation="contactEvidence")])])
    probe.store.save_change(dict(incidentId=probe.incident,expectedRevision=3,owner="B",operationId="explicit-prior-contact-fixture",
                                 changeKind="fictionalContactPrerequisite",records=records))


def stub_a(probe, work_ref, changed=False):
    before=probe.store.get_incident(probe.incident)
    h=before["handover"]
    findings=h["findings"]+(" Updated producer findings." if changed else "")
    probe.store.save_change(dict(incidentId=probe.incident,expectedRevision=before["incidentRevision"],operationId="A-STUB-fulfils-investigation",
        owner="A",changeKind="fictionalARecordStub",handover={**h,"findings":findings,"outstandingActions":[a for a in h["outstandingActions"] if a!="investigation"]},
        records=[dict(recordId="A-STUB-INVESTIGATION",kind="investigation",data=dict(fictionalSeed=True,riskFinding=h["riskFinding"],findings=findings),
                      links=[dict(targetRecordId=work_ref,relation="fulfilsWork")])]))


def check_closure(probe, result):
    decision=probe.store.list_records(probe.incident,"reviewDecision")[0]
    require(result["bResult"]["authorisedReviewId"]==decision["recordId"] and result["incidentRevision"]==decision["revision"]
            and decision["data"]["requiredActionsComplete"] is True,"Closure result differs from the authorised decision.")


def review(probe):
    scenario=probe.scenario
    if scenario=="contact-closure":
        seed_contact(probe)
    if scenario=="denied-reviewer":
        probe.review_policy={**probe.review_policy,"reviewerIds":["other-fictional-reviewer"]}
    probe.configure("all")
    probe.start()
    task=probe.task("AuthorisedReview")
    display=probe.fields(task,"contactOutcomes")
    require(display["saleStatus"]=="suspended" and isinstance(display["contactOutcomes"],str),"Invalid review Form fields.")
    if scenario in ("denied-reviewer","stale-review"):
        if scenario=="stale-review":
            probe.store.save_change(dict(incidentId=probe.incident,expectedRevision=4,operationId="external-A-case-change",owner="A",changeKind="fictionalConcurrentCaseChange",records=[]))
        review_form(probe,"closed")
        recovery=probe.task("RecoverOpenCase")
        require(not probe.store.list_records(probe.incident,"reviewDecision"),"Invalid review persisted.")
        probe.observations.append(dict(stage="recovered",taskKey=recovery["userTaskKey"],variables=probe.fields()))
    elif scenario.endswith("closure"):
        review_form(probe,"closed")
        result=probe.outcome("closed")
        check_closure(probe,result)
        require(result["incidentRevision"]==5,"Unexpected closure revision.")
    elif scenario=="blocked-correction":
        review_form(probe,"closed")
        correction=probe.task("AuthorisedReview")
        require("contact evidence" in probe.fields(correction,"reviewFeedback")["reviewFeedback"].lower()
                and probe.store.get_incident(probe.incident)["incidentRevision"]==3,"Missing contact did not block closure.")
        review_form(probe,"investigate","Recheck producer evidence.")
        probe.outcome("investigate")
    else:
        if scenario=="both-revisit":
            review_form(probe,"both",BOTH_WORK)
            result=probe.outcome("both")
            require(result["incidentRevision"]==4,"Unexpected outgoing combined work revision.")
            premature=probe.start()
            probe.task("RecoverOpenCase")
            require(len(probe.store.list_records(probe.incident,"notificationAttempt"))==2,"Communication ran ahead of investigation.")
            probe.client.request("POST",f"/process-instances/{premature}/cancellation",{})
            stub_a(probe,result["bResult"]["furtherWorkRef"])
            probe.start()
        else:
            review_form(probe,"communication","Send clarified instructions.\nRecipients: CUS-02")
        fields=prepare(probe)
        require(fields["recipientCount"]==1 and fields["targetOrderRefs"]=="ORD-03","Repeat scope differs from the authorised customer.")
        review_form(probe,"investigate","Gather remaining producer evidence.")
        result=probe.outcome("investigate")
        attempts=probe.store.list_records(probe.incident,"notificationAttempt")
        require(result["incidentRevision"]==(9 if scenario=="both-revisit" else 8) and
                [r["data"]["customerId"] for r in attempts].count("CUS-02")==2 and len(attempts)==3,"Unexpected repeated-attempt history.")


def feedback(probe):
    scenario=probe.scenario
    if scenario!="accepted-closure":
        probe.controls["CUS-02"]="failed"
    probe.configure("all")
    probe.start()
    require(prepare(probe)["recipientCount"]==2,"Unexpected initial recipient count.")
    if scenario=="accepted-closure":
        probe.task("AuthorisedReview")
        require(probe.store.get_incident(probe.incident)["handover"]["outstandingActions"]==["authorisedReview"],"Accepted sending did not clear communication work.")
        review_form(probe,"closed")
        check_closure(probe,probe.outcome("closed"))
        require(not probe.store.list_records(probe.incident,"followUp"),"Accepted sending fabricated contact.")
        return
    follow(probe)
    if scenario=="mixed-unresolved":
        review_form(probe,"closed")
        fields=probe.fields(probe.task("AuthorisedReview"),"reviewFeedback")
        require(any(term in fields["reviewFeedback"] for term in ("follow-up","Outstanding action")) and
                not probe.store.list_records(probe.incident,"reviewDecision"),"Unresolved follow-up did not block closure.")
        probe.observations.append(dict(stage="closureCorrected",fields=fields))
        return
    original=probe.store.list_records(probe.incident,"notificationAttempt")
    review_form(probe,"both",BOTH_WORK)
    work_ref=probe.outcome("both")["bResult"]["furtherWorkRef"]
    stub_a(probe,work_ref,scenario=="targeted-changed")
    probe.start()
    probe.task("PrepareCommunication")
    targets=probe.fields(required="bPlan")["bPlan"]["targets"]
    require([(r["customerId"],[l["orderId"] for l in r["orderLinks"]]) for r in targets]==[("CUS-02",["ORD-03"])],"Changed investigation expanded the authorised repeat scope.")
    prepare(probe,"Targeted updated fictional advice.")
    follow(probe)
    follow(probe)
    review_form(probe,"investigate","Check remaining producer evidence.")
    probe.outcome("investigate")
    saved=probe.store.list_records(probe.incident,"notificationAttempt")
    require(len(saved)==3 and all(r in saved for r in original),"Targeted repeat did not preserve earlier attempts.")
    probe.observations.append(dict(stage="targetedRevisit",targets=targets,workRef=work_ref,attemptsPreserved=True,note="A record stub only."))


def setup(client):
    from probe_support import deploy
    run_id=uuid4().hex
    process="BRFN_SetupProbe_"+run_id
    job_type="brfn-setup-probe-"+run_id
    xml=f"""<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" xmlns:zeebe="http://camunda.org/schema/zeebe/1.0" targetNamespace="urn:brfn:setup">
<bpmn:process id="{process}" isExecutable="true"><bpmn:startEvent id="Start"/><bpmn:serviceTask id="ConnectionProbe"><bpmn:extensionElements><zeebe:taskDefinition type="{job_type}"/></bpmn:extensionElements></bpmn:serviceTask>
<bpmn:userTask id="ReviewProbe"><bpmn:extensionElements><zeebe:userTask/></bpmn:extensionElements></bpmn:userTask><bpmn:endEvent id="End"/>
<bpmn:sequenceFlow id="F1" sourceRef="Start" targetRef="ConnectionProbe"/><bpmn:sequenceFlow id="F2" sourceRef="ConnectionProbe" targetRef="ReviewProbe"/><bpmn:sequenceFlow id="F3" sourceRef="ReviewProbe" targetRef="End"/></bpmn:process></bpmn:definitions>"""
    deploy(client,{process+".bpmn":xml.encode()})
    instance=client.request("POST","/process-instances",dict(processDefinitionId=process))["processInstanceKey"]
    job=poll(lambda:next(iter(client.activate(job_type,worker="brfn-local-setup-probe")),None),"isolated service job")
    require(job["processInstanceKey"]==instance,"Unexpected setup job instance.")
    client.request("POST",f"/jobs/{job['jobKey']}/completion",{"variables":{"setupProbeComplete":True}})
    task=poll(lambda:client.task(instance,"ReviewProbe","CREATED"),"isolated user task")
    username=os.getenv("CAMUNDA_BASIC_AUTH_USERNAME","demo")
    prefix=f"/user-tasks/{task['userTaskKey']}"
    client.request("POST",prefix+"/assignment",dict(assignee=username))
    client.request("POST",prefix+"/completion",{"variables":{"setupProbeReview":"complete"}})
    def audit():
        try:
            return read_trusted_completion(client,{k:task[k] for k in ("processInstanceKey","elementInstanceKey","userTaskKey")})
        except CompletionEvidencePending:
            return None
    evidence=poll(audit,"authenticated completion audit")
    require(evidence["actorId"]==username,"Unexpected completing operator.")
    print(json.dumps(dict(result="passed",scope="Isolated setup probe.",processId=process,processInstanceKey=instance,workerJobsCompleted=1,completion=evidence),indent=2))


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group",choices=["setup",*SCENARIOS])
    args=parser.parse_args(argv)
    client=Camunda()
    group=args.group
    if group=="setup":
        return setup(client)
    selected=os.getenv("BRFN_PROBE_SCENARIOS",",".join(SCENARIOS[group])).split(",")
    require(all(s in SCENARIOS[group] for s in selected),"Unknown diagnostic scenario.")
    run_id=uuid4().hex
    directory=DEMO/".local"/DIRECTORIES[group]/run_id
    reports=[]
    for scenario in selected:
        p=NativeProbe(client,group,scenario,run_id,directory,profile(group,scenario))
        try:
            p.deploy()
            {"communication":communication,"notifications":notifications,"review":review,"feedback":feedback}[group](p)
            reports.append(p.report())
            save_json(directory/"run.json",dict(runId=run_id,group=group,reports=reports,notificationPolicy=p.notification,reviewPolicy=p.review_policy,
                       scope="Isolated native B workflows, fictional notifications and an explicit A record stub on revisits."))
            print(json.dumps(dict(scenario=scenario,result="passed",instances=p.instances)),flush=True)
        finally:
            p.close()
    print(json.dumps(dict(result="passed",scenarios=len(reports),reportPath=str(directory/"run.json"))))


if __name__=="__main__":
    main()
