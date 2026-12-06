"""Small client for the local Camunda 8 Run REST API."""

import base64
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

DEFAULT_URL = "http://127.0.0.1:8080/v2"


class CamundaError(RuntimeError):
    def __init__(self, status, body):
        self.status = status
        message = f"Camunda HTTP {status}: {body}" if status else f"Camunda connection failed: {body}"
        super().__init__(message)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


class Camunda:
    def __init__(self, url=None):
        self.url = (url or os.getenv("CAMUNDA_REST_ADDRESS", DEFAULT_URL)).rstrip("/")
        target = urlsplit(self.url)
        if (
            target.scheme not in {"http", "https"}
            or target.hostname not in {"127.0.0.1", "::1", "localhost"}
            or target.username is not None or target.query or target.fragment
        ):
            raise ValueError("Use a loopback Camunda URL without embedded credentials.")
        if os.getenv("CAMUNDA_AUTH_STRATEGY", "BASIC") != "BASIC":
            raise ValueError("The local demo requires Basic authentication for staff audit records.")
        username = os.getenv("CAMUNDA_BASIC_AUTH_USERNAME", "demo")
        password = os.getenv("CAMUNDA_BASIC_AUTH_PASSWORD", "demo")
        if not username.strip() or not password:
            raise ValueError("Local Basic credentials must not be blank.")
        credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
        self.headers = {"Authorization": f"Basic {credentials}", "Content-Type": "application/json"}
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def request(self, method, path, body=None):
        data = None if body is None else json.dumps(body, allow_nan=False).encode()
        return self.request_bytes(method, path, data, "application/json")

    def request_bytes(self, method, path, data, content_type):
        headers = {**self.headers, "Content-Type": content_type}
        request = Request(self.url + path, data=data, method=method, headers=headers)
        try:
            with self.opener.open(request, timeout=12) as response:
                content = response.read()
                return json.loads(content) if content else None
        except HTTPError as error:
            raise CamundaError(error.code, error.read().decode(errors="replace")) from error
        except (URLError, TimeoutError, ConnectionError) as error:
            raise CamundaError(None, path) from error

    def activate(self, job_type, worker="brfn-functionality-a", lease_ms=30_000):
        result = self.request("POST", "/jobs/activation", {
            "type": job_type, "worker": worker, "timeout": lease_ms,
            "maxJobsToActivate": 1, "requestTimeout": 250,
        })
        return result.get("jobs", []) if result else []

    def task(self, process_key, element_id, state):
        result = self.request("POST", "/user-tasks/search", {"filter": {
            "processInstanceKey": process_key, "elementId": element_id, "state": state,
        }, "sort": [{"field": "completionDate", "order": "DESC"}]})
        return next(iter(result["items"]), None)

    def completion_actor(self, task):
        scope = {name: task[name] for name in ("processInstanceKey", "elementInstanceKey", "userTaskKey")}
        expected = scope | {"entityType": "USER_TASK", "operationType": "COMPLETE", "result": "SUCCESS"}
        result = self.request("POST", "/audit-logs/search", {"filter": expected, "page": {"limit": 2}})
        if result["page"]["hasMoreTotalItems"] or len(result["items"]) != 1:
            return None
        entry = result["items"][0]
        expected.update(category="USER_TASKS", actorType="USER")
        if all(entry.get(name) == value for name, value in expected.items()):
            actor = entry.get("actorId")
            return actor if isinstance(actor, str) and actor.strip() else None
        return None
