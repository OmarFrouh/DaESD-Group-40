"""Resolve an unknown outcome in the fictional notification journal."""

import argparse
import json
import os
from contextlib import closing
from pathlib import Path

from notification_adapter import NotificationAdapter
from notification_policy import read_demo_policy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--operation", required=True)
    parser.add_argument("--outcome", choices=("accepted", "failed"), required=True)
    parser.add_argument("--explanation", required=True)
    args = parser.parse_args()
    path = os.environ.get("BRFN_DB_PATH", "")
    if not path.strip():
        parser.error("Set BRFN_DB_PATH to the rehearsal's SQLite database.")
    policy = read_demo_policy()
    with closing(NotificationAdapter(Path(path).resolve())) as adapter:
        evidence = {"explanation": args.explanation, "source": "explicitLocalSimulationCli",
                    "policyId": policy["policyId"]}
        result = adapter.reconcile(args.operation, args.outcome, evidence)
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
