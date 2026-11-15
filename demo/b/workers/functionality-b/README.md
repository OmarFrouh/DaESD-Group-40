# Functionality B workers

B uses TypeScript, Node 24+ and Camunda 8 Run 8.10.9. Its seven workers load the case, identify affected customers, save a zero-recipient result when relevant, send notices, record follow-up, assemble review evidence and save the authorised decision. A checks the decision before closing the case.

## Run with A

The [joint setup](../../../README.md) covers deployment, Forms, worker commands and the shared SQLite file. Run the npm commands from `demo/b`. Use one B worker process per rehearsal so its subscriptions and simulator settings match the case.

For the joint rehearsal, use `runtime/notification-accepted-demo.json` and `runtime/review-accepted-demo.json` together. For a test that requires separate contact evidence, use `runtime/notification-demo.json` and `runtime/review-demo.json` together. The worker checks that the policies match at startup. Simulator acceptance records sending. Failed follow-up keeps the case open until the required work is resolved.

The notification and review workers check the authenticated completion record for the exact Camunda task. Camunda may index this record after the task completes. The worker retries the current job when the evidence is delayed and moves to recovery if it still cannot verify the completion. The local `demo` account is the rehearsal identity.

## Windows launcher

With `c8ctl` installed, run `npm.cmd run camunda:install` and `npm.cmd run camunda:start` from `demo/b`. The launcher downloads Camunda 8 Run 8.10.9 and uses [the local configuration](../../runtime/camunda-local.yaml). After building, `npm.cmd run doctor` checks the Camunda version, authentication, API access and database path. `npm.cmd run camunda:stop` stops the runtime and keeps its history. If the launcher reports a path with spaces, use a checkout path without spaces.

## Tests

- `npm test` builds the workers and checks the contracts, SQLite writes, notification history and authorised review.
- `npm run worker:probe` checks the local Camunda connection and authenticated task completion.
- `npm run b:standalone -- confirmed` creates an isolated B case and deploys B with its three Forms. Set the two policy paths before running it. The terminal prints the instance key for Tasklist and Operate. An interrupted run can resume with `npm run b:standalone -- resume RUN_ID`.
- `npm run workers:feedback:probe` checks B’s feedback paths with a stand-in for A’s saved return work. The [joint Camunda results](../../../../docs/operational-traceability.md#local-camunda-checks-15-november-2026) cover both workers together.
