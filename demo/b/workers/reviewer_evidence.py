"""Authenticate a native task completion using Camunda audit records."""
import re
from datetime import datetime

SCOPE = ("processInstanceKey", "elementInstanceKey", "userTaskKey")
SUCCESS = dict(entityType="USER_TASK", operationType="COMPLETE", category="USER_TASKS", result="SUCCESS")


class CompletionEvidencePending(Exception):
    pass


def timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def decode_audit_page(response):
    items = response["items"]
    total = response["page"]["totalItems"]
    more = response["page"]["hasMoreTotalItems"]
    if not isinstance(items, list) or type(total) is not int or total < len(items) or type(more) is not bool:
        raise ValueError("Audit API returned invalid pagination.")
    for row in items:
        if not re.fullmatch(r"[0-9]+-[0-9]+", row["auditLogKey"]):
            raise ValueError("Invalid composite audit key.")
        timestamp(row["timestamp"])
        for key in SCOPE:
            if row[key] is not None and not re.fullmatch("[0-9]+", row[key]):
                raise ValueError("Invalid audit scope key.")
        for key in SUCCESS:
            if not nonblank(row[key]):
                raise ValueError("Invalid audit field " + key)
        for key in ("actorId", "actorType"):
            if row[key] is not None and not nonblank(row[key]):
                raise ValueError("Invalid audit field " + key)
    return dict(records=items, totalItems=total, hasMore=more)


def select_trusted_completion(records, scope):
    expected = {**scope, **SUCCESS}
    matches = [row for row in records if all(row.get(k) == v for k, v in expected.items())]
    if not matches:
        raise CompletionEvidencePending("The authenticated completion record is not indexed yet.")
    if len(matches) != 1:
        raise ValueError("Multiple authenticated completion records match this task occurrence.")
    row = matches[0]
    if row.get("actorType") != "USER" or not nonblank(row.get("actorId")) or not nonblank(row.get("auditLogKey")):
        raise ValueError("Authenticated completion evidence is incomplete.")
    timestamp(row["timestamp"])
    return {**scope, **{key: row[key] for key in ("actorId", "auditLogKey", "timestamp")}}


def search_audit_records(client, scope=None):
    filters = {**scope, "entityType": "USER_TASK", "operationType": "COMPLETE", "result": "SUCCESS"} if scope else {}
    body = {"filter": filters, "page": {"limit": 100 if scope else 1}}
    return decode_audit_page(client.request("POST", "/audit-logs/search", body))


def read_trusted_completion(client, scope):
    page = search_audit_records(client, scope)
    if page["hasMore"] or page["totalItems"] > len(page["records"]):
        raise ValueError("Completion audit evidence is truncated.")
    return select_trusted_completion(page["records"], scope)
