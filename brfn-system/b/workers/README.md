# Functionality B workers

B uses Python and the shared SQLite database. The seven jobs load the incident, identify affected customers, record a zero-recipient result, send simulated notices, record follow-up, assemble the review and save the authorised decision. A checks the saved decision before closing a joint case.

Follow the [joint demo setup](../../README.md) to deploy the models and forms and start both workers. The [worker launcher](run_b_workers.py) maps BPMN job types to handlers. The [notification adapter](notification_adapter.py) records the simulated outcomes in SQLite.

## Local checks

### Run the independent checks

Run from the repository root with Python 3.11 or later. The unit tests run without Camunda. For the live checks, follow the engine install and start steps in the [joint demo's manual setup](../../README.md#manual-setup) for a fresh, dedicated Camunda 8 Run 8.10.9 instance. The checks start their own workers. Use the port printed by your installation if it differs from the example.

```powershell
py -3 brfn-system/run_demo.py test

$env:CAMUNDA_REST_ADDRESS = 'http://127.0.0.1:18084/v2'
$env:CAMUNDA_AUTH_STRATEGY = 'BASIC'
$env:CAMUNDA_BASIC_AUTH_USERNAME = 'demo'
$env:CAMUNDA_BASIC_AUTH_PASSWORD = 'demo'

py -3 brfn-system/b/workers/doctor.py
py -3 brfn-system/b/workers/probe.py setup
py -3 brfn-system/b/workers/probe.py communication
py -3 brfn-system/b/workers/probe.py notifications
py -3 brfn-system/b/workers/probe.py review
py -3 brfn-system/b/workers/probe.py feedback
py -3 brfn-system/scripts/verify_worker_restart.py --url $env:CAMUNDA_REST_ADDRESS
```

On macOS, use `python3` for the commands and `export NAME=value` for the four environment variables. Pass `--url "$CAMUNDA_REST_ADDRESS"` to the restart script.

- `doctor.py` checks the engine, authentication, job activation and audit API. The `setup` probe also completes a native task and checks its audit entry.
- The four B probe groups cover 25 scenarios and write evidence under `brfn-system/.local`. The revisit checks use a saved test record in place of a live A process.
- The restart script deploys both workflows and starts its own workers. It stops B before the send job, verifies that no attempt is recorded while B is offline, and checks that the same child instance resumes with two terminal simulated sends, A's saved closure and the reporter outcome. The evidence is saved under `brfn-system/.local/restart-check-*/evidence.json`. The optional `--supervised` mode requires POSIX signals.

For the final independent run, use a fresh run directory and a new SQLite fixture per joint case. Record the commit, platform, Camunda version and evidence for each of the [eight verification paths](../../../docs/operational-traceability.md#sprint-3-independent-windows-verification-6-december-2026). Report the isolated B probes and the joint A–B results separately.

## Standalone Tasklist check

Use a dedicated local Camunda installation. Export `BRFN_NOTIFICATION_POLICY_PATH=runtime/notification-accepted-demo.json` and `BRFN_REVIEW_POLICY_PATH=runtime/review-accepted-demo.json`. Run `python3 brfn-system/b/workers/standalone_run.py confirmed` or use `no-matches` for a zero-recipient case. Complete the forms in Tasklist and inspect the printed instance in Operate. To resume, run the same script with `resume RUN_ID` and the original settings.

For a simulated send whose outcome is unknown, use `notification_reconcile.py --operation ID --outcome accepted|failed --explanation TEXT` with the original `BRFN_DB_PATH` and notification policy. The explanation becomes part of the simulator journal.
