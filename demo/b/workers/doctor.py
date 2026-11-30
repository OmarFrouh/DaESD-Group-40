"""Check local Camunda authentication, version, job activation and audit API."""

import json
import os
from urllib.error import HTTPError
from urllib.request import Request
from uuid import uuid4

from probe_support import DEMO, JOBS
from reviewer_evidence import search_audit_records
from run_b_workers import Camunda


def main():
    client = Camunda()
    try:
        with client.opener.open(Request(client.url + "/topology"), timeout=12):
            raise RuntimeError("The local Camunda topology API allowed unauthenticated access.")
    except HTTPError as error:
        if error.code != 401:
            raise
    versions = {broker["version"] for broker in client.request("GET", "/topology")["brokers"]}
    if versions != {"8.10.9"}:
        raise RuntimeError("Use Camunda Run 8.10.9 for this local rehearsal.")
    if client.activate("brfn-setup-unused-" + uuid4().hex, worker="brfn-setup-doctor"):
        raise RuntimeError("Unexpected job in the isolated diagnostic poll.")
    search_audit_records(client)
    database = (DEMO / os.getenv("BRFN_DB_PATH", ".local/data/brfn-demo.sqlite")).resolve()
    print(json.dumps({
        "result": "connected", "restAddress": client.url, "runtimeVersion": "8.10.9",
        "unauthenticatedRequest": "rejected with 401", "jobActivation": "reachable",
        "auditLog": "reachable", "databasePath": str(database), "databaseExists": database.is_file(),
        "businessJobTypes": list(JOBS.values()),
    }, indent=2))


if __name__ == "__main__":
    main()
