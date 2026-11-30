"""Resolve requested work through saved evidence and directed record links."""


def linked(snapshot, source, target, relation):
    return any(
        link["sourceRecordId"] == source and link["targetRecordId"] == target and link["relation"] == relation
        for link in snapshot["links"]
    )


def work_superseded(snapshot, work):
    return any(
        r["kind"] == "furtherWork"
        and r["revision"] > work["revision"]
        and isinstance(r["data"].get("carriedForwardWorkRefs"), list)
        and work["recordId"] in r["data"]["carriedForwardWorkRefs"]
        and linked(snapshot, r["recordId"], work["recordId"], "supersedesWork")
        for r in snapshot["records"]
    )


def investigation_fulfilled(snapshot, work):
    return any(
        r["kind"] == "investigation"
        and r["owner"] == "A"
        and r["revision"] > work["revision"]
        and r["data"].get("riskFinding") in ("confirmed", "noRisk", "undetermined")
        and isinstance(r["data"].get("findings"), str)
        and linked(snapshot, r["recordId"], work["recordId"], "fulfilsWork")
        for r in snapshot["records"]
    )


def communication_fulfilled(snapshot, work):
    for r in snapshot["records"]:
        if r["kind"] != "notificationResults" or r["revision"] <= work["revision"]:
            continue
        data, ref = r["data"], work["recordId"]
        if (
            data.get("stage") == "sendComplete"
            and data.get("workRequestRef") == ref
            or data.get("completedWorkRef") == ref
            or data.get("assessmentType") == "zeroRecipients"
            and isinstance(data.get("criteria"), dict)
            and data["criteria"].get("workRequestRef") == ref
        ):
            return True
    return False


def pending_further_work(snapshot):
    pending = []
    for r in snapshot["records"]:
        if r["kind"] != "furtherWork" or work_superseded(snapshot, r):
            continue
        action = r["data"].get("action")
        if (
            action not in ("investigate", "both", "communication")
            or action in ("investigate", "both")
            and not investigation_fulfilled(snapshot, r)
            or action in ("communication", "both")
            and not communication_fulfilled(snapshot, r)
        ):
            pending.append(r)
    return pending


def active_communication_work(snapshot):
    return next(
        (
            r
            for r in snapshot["records"]
            if r["kind"] == "furtherWork"
            and r["data"].get("action") in ("communication", "both")
            and not work_superseded(snapshot, r)
            and not communication_fulfilled(snapshot, r)
        ),
        None,
    )
