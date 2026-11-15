# Run UC3 in Camunda

A handles the report, investigation and containment. B handles customer communication, follow-up and authorised review. Both use the same SQLite file. A checks B's saved decision before it closes the incident.

## Setup

Use Camunda 8 Run 8.10.9, Python 3.11+ and Node 24+. Start Camunda 8 Run with Basic authentication and open Tasklist and Operate on its local HTTP address. The commands below use the default port and local demo account.

From the repository root, prepare a new database. The catalog profile creates fictional historical orders and starts with no incidents.

```sh
export CAMUNDA_REST_ADDRESS=http://127.0.0.1:8080/v2
export CAMUNDA_AUTH_STRATEGY=BASIC
export CAMUNDA_BASIC_AUTH_USERNAME=demo
export CAMUNDA_BASIC_AUTH_PASSWORD=demo
export BRFN_DB_PATH="$PWD/demo/b/.local/rehearsal.sqlite"
(cd demo/b && npm ci && npm run build && npm run db:init -- --profile catalog)
python3 demo/init_a_storage.py "$BRFN_DB_PATH"
```

Use the same absolute database path in both worker terminals. Choose a fresh path for a new rehearsal. Initialisation refuses to overwrite an existing database.

Deploy [A](../models/operational-a.bpmn), [B](../models/operational-b.bpmn), all [A Forms](forms) and all [B Forms](b/forms) together. Save A's process definition key from the deployment result. In the A terminal, use that key to start:

```sh
python3 demo/run_a_worker.py --definition-key "$A_DEFINITION_KEY"
```

In the B terminal, export the same Camunda and database settings. Run the following from the repository root:

```sh
export BRFN_NOTIFICATION_POLICY_PATH=runtime/notification-accepted-demo.json
export BRFN_REVIEW_POLICY_PATH=runtime/review-accepted-demo.json
export BRFN_NOTIFICATION_SCENARIO=accept-all
(cd demo/b && npm run workers:all)
```

Those policies are for the fictional demo. Acceptance records that the simulator accepted the send. Delivery and contact require separate evidence. Change the scenario to `mixed` before starting B on a fresh rehearsal to fail contact for `CUS-02`.

## Demo path

For Monday, use steps 1 to 4 for one confirmed complaint through to closure. The [demo plan](../docs/meeting-notes.md#monday-demo-plan) records who presents each part.

1. In Tasklist, start A and register a concern for `PROD-01` with a fresh report reference. Ask the producer for a batch check and choose to wait for the reply.
2. In the A terminal environment, run `python3 demo/publish_demo_reply.py REPORT-DEMO-01` with the reference used in Tasklist. The script saves and publishes the fictional reply.
3. Assess the issue as confirmed, record possible customer impact and approve the appropriate suspension. In Operate, check that A calls B with the same incident ID and linked orders.
4. In B, prepare the notice and open authorised review. For the basic run, approve closure after reviewing the evidence. In Operate check that A verifies the B decision and closes the incident.
5. For a repeat notice, choose **Investigation then communication** at the first B review. Use three separate lines in Requested work: `Investigation: Recheck the batch evidence.`, `Communication: Send the updated advice.`, and `Recipients: CUS-02`. Update the findings in A and complete the requested investigation. In B, check that the repeat scope contains only `CUS-02` and that both original outcomes remain in the history.

If B is waiting on the Camunda audit record, the worker retries the current job. If Tasklist shows **Resolve issue before retrying**, check the B process variables and worker diagnostics in Operate before completing the recovery task.

Run component checks from the repository root:

```sh
(cd demo/b && npm test)
BRFN_B_DATABASE_DIR="$PWD/demo/b/database" python3 -m unittest discover -s demo -v
```

See [requirements, checks and open decisions](../docs/operational-traceability.md).
