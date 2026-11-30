# Functionality B workers

B uses Python and the shared SQLite database. The seven jobs load the incident, identify affected customers, record a zero-recipient result, send simulated notices, record follow-up, assemble the review and save the authorised decision. A checks the saved decision before closing a joint case.

Follow the [joint demo setup](../../README.md) to deploy the models and forms and start both workers. The [worker launcher](run_b_workers.py) maps BPMN job types to handlers. The [notification adapter](notification_adapter.py) records the simulated outcomes in SQLite.

## Local checks

Run these commands from the repository root. For a different Camunda installation, set `CAMUNDA_REST_ADDRESS` to its local API address, including `/v2`.

- `python3 demo/run_demo.py test` checks the worker and database logic.
- `python3 demo/b/workers/doctor.py` checks the local engine, authentication and audit API.
- `python3 demo/b/workers/probe.py setup` runs a small native task and checks the completion audit.
- `python3 demo/b/workers/probe.py communication`, `notifications`, `review` or `feedback` runs the named group of B checks. The probe writes its evidence under `demo/.local`.

## Standalone Tasklist check

Use a dedicated local Camunda installation. Export `BRFN_NOTIFICATION_POLICY_PATH=runtime/notification-accepted-demo.json` and `BRFN_REVIEW_POLICY_PATH=runtime/review-accepted-demo.json`. Run `python3 demo/b/workers/standalone_run.py confirmed` or use `no-matches` for a zero-recipient case. Complete the forms in Tasklist and inspect the printed instance in Operate. To resume, run the same script with `resume RUN_ID` and the original settings.

For a simulated send whose outcome is unknown, use `notification_reconcile.py --operation ID --outcome accepted|failed --explanation TEXT` with the original `BRFN_DB_PATH` and notification policy. The explanation becomes part of the simulator journal.
