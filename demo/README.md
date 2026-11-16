# Run the UC3 demo in Camunda

Operational A records the complaint, investigates it and decides whether to suspend sales. Operational B prepares customer notices and records the review. A checks B's saved decision before it closes the case.

## Start Camunda

Use Camunda 8 Run 8.10.9, Python 3.11+ and Node.js 24+. These commands use macOS Terminal on an Apple silicon Mac. Download the Camunda 8 Run ZIP for your machine and adjust the archive name or location if needed. [Camunda 8 Run setup](https://docs.camunda.io/docs/self-managed/quickstart/developer-quickstart/c8run/install-start/)

From the repository root, make a fresh practice folder and extract Camunda into it. The local configuration enables Basic authentication for the demo account. Git ignores the practice folder.

```zsh
REPO_DIR="$PWD"
PRACTICE_DIR="$REPO_DIR/demo/b/.local/demo-practice"

mkdir -p "$REPO_DIR/demo/b/.local"
mkdir "$PRACTICE_DIR" &&
unzip -q "$HOME/Downloads/camunda8-run-8.10.9-darwin-aarch64.zip" -d "$PRACTICE_DIR" &&
cp demo/b/runtime/camunda-local.yaml "$PRACTICE_DIR/c8run-8.10.9/practice.yaml"
```

```zsh
cd "$PRACTICE_DIR/c8run-8.10.9"
mkdir -p log camunda-data
export C8RUN_SECRETS_DIR="$PWD/secrets"
./c8run start --no-browser --disable-connectors --port 18084 --config practice.yaml
```

When the startup message confirms Camunda is running, open [Tasklist](http://localhost:18084/tasklist) and [Operate](http://localhost:18084/operate) in separate tabs. Sign in as `demo` with password `demo`. Tasklist is where we complete Forms. Operate shows the path each case follows.

## Seed SQLite and deploy the models

Use the same setup Terminal. The settings file gives both workers the same Camunda address and SQLite file. The `catalog` profile loads fictional products, producers, customers and orders. The A setup adds its incident tables. The first complaint is entered live.

```zsh
cd "$REPO_DIR"
cat > "$PRACTICE_DIR/workers.env" <<EOF
export CAMUNDA_REST_ADDRESS=http://127.0.0.1:18084/v2
export CAMUNDA_AUTH_STRATEGY=BASIC
export CAMUNDA_BASIC_AUTH_USERNAME=demo
export CAMUNDA_BASIC_AUTH_PASSWORD=demo
export BRFN_DB_PATH="$PRACTICE_DIR/brfn-demo.sqlite"
EOF

source "$PRACTICE_DIR/workers.env"
(cd demo/b && npm ci && npm run build && npm run db:init -- --profile catalog) &&
python3 -B demo/init_a_storage.py "$BRFN_DB_PATH"
```

Wait for **Functionality A storage is ready**. For the demo, `PROD-01` starts available for sale and belongs to `SUP-01`. The [seed](b/database/seed.sql) gives it three fulfilled orders.

| Orders | Customer | Product |
| --- | --- | --- |
| `ORD-01`, `ORD-02` | `CUS-01` | `PROD-01` |
| `ORD-03` | `CUS-02` | `PROD-01` |
| `ORD-04` | `CUS-03` | `PROD-OTHER` |

Send [A](../models/operational-a.bpmn), [B](../models/operational-b.bpmn), and all [A Forms](forms) and [B Forms](b/forms) in one deployment. The check confirms both models and 23 Forms, then puts A's deployed definition key in the settings file.

```zsh
resources=()
for file in models/operational-{a,b}.bpmn demo/forms/*.form demo/b/forms/*.form; do
  resources+=(-F "resources=@$file")
done

curl -fsS -u demo:demo "${resources[@]}" "$CAMUNDA_REST_ADDRESS/deployments" \
  > "$PRACTICE_DIR/deployment.json" &&
python3 - "$PRACTICE_DIR" <<'PY'
import json
import sys
from pathlib import Path

folder = Path(sys.argv[1])
items = json.loads((folder / "deployment.json").read_text())["deployments"]
keys = {}
for item in items:
    process = item.get("processDefinition")
    if process:
        keys[process["processDefinitionId"]] = process["processDefinitionKey"]

if set(keys) != {"BRFN_FunctionalityA", "BRFN_FunctionalityB"}:
    raise SystemExit("Expected both A and B in the deployment.")
if sum(bool(item.get("form")) for item in items) != 23:
    raise SystemExit("Expected 23 Forms in the deployment.")

with (folder / "workers.env").open("a") as settings:
    key = keys["BRFN_FunctionalityA"]
    settings.write(f"export A_DEFINITION_KEY={key}\n")
print(f"Deployed A, B and 23 Forms. A definition key: {key}")
PY
```

## Start the workers

Open two more Terminal tabs at the repository root. Keep the setup tab for publishing the fictional producer reply. The workers do the automatic tasks, such as looking up orders or recording a notice outcome.

In the **A worker** tab, load the settings and start the Python worker for the deployed version of A.

```zsh
source demo/b/.local/demo-practice/workers.env
python3 -B demo/run_a_worker.py --definition-key "$A_DEFINITION_KEY"
```

In the **B worker** tab, load the same settings and start the TypeScript workers with the demo policies.

```zsh
source demo/b/.local/demo-practice/workers.env
export BRFN_NOTIFICATION_POLICY_PATH=runtime/notification-accepted-demo.json
export BRFN_REVIEW_POLICY_PATH=runtime/review-accepted-demo.json
export BRFN_NOTIFICATION_SCENARIO=accept-all
(cd demo/b && npm run workers:all)
```

A prints **A worker watching definition**. B lists seven subscribed job types. Keep both tabs running. The `accept-all` setting makes the simulator accept each send. Delivery and successful contact require separate evidence.

## Run one complaint

In Tasklist, use **☰ → Processes → Functionality A → Start process**. If **Register concern** does not open automatically, find it under **☰ → Tasks**. Use **Assign to me** on each task when needed, fill in the Form and click **Complete Task**.

### A. Investigate and suspend the listing

| Task | Values for this run |
| --- | --- |
| **Register concern** | **Report reference** `DEMO-A-01`. **Reporter role** Marketplace administrator. **What was reported?** A customer reported a possible broken seal on a food package. **Product reference, if known** `PROD-01`. Supporting information can be left blank. |
| **Review urgency and evidence needed** | Check that the product is `PROD-01` and the producer is `SUP-01`. Tick **Request further information from the producer** and **Wait for the producer reply when appropriate**. Leave the other boxes clear. For **Questions for the producer**, enter “Please check the affected batch for a broken seal.” |
| **Review producer wait or release with gaps** | Leave this task open. In the setup Terminal, run the reply command below. The reply records that the fictional producer confirmed a seal defect. |
| **Assess findings and customer impact** | Set **Risk finding** to **Confirmed**. Tick **Customers may be affected**. For **Findings and reasons**, enter “The producer confirmed a broken seal. Customers who bought the affected product may be affected.” Leave the investigation-requested-by-B box clear. |
| **Decide whether to suspend sale** | Tick **Approve temporary suspension**. Enter `PROD-01` in **Product reference covered by the decision**. For **Reason for the decision**, enter “Pause sales while affected customers are warned about the confirmed seal defect.” |

Publish the reply when A is waiting. Use the same report reference entered in **Register concern**. The script finds that report's saved request and sends the matching message to Camunda.

```zsh
python3 -B demo/publish_demo_reply.py DEMO-A-01
```

In Operate, open **Processes** and click A's **Process Instance Key**. Collapse **Filter** if the key is hidden. **Instance History** shows the completed steps and the active step. Once A reaches **Hand over to B**, click that box, then **Details → Called Process Instance** to open B. Compare the `incidentId` in both instances under **Variables**. A starts B automatically.

### B. Prepare the notice and review the case

1. In Tasklist, open **Prepare targeted message**. Check for **2 customers** and `ORD-01`, `ORD-02`, `ORD-03`. Select **Email** and enter “Please set the affected product aside, do not use it, and wait for further advice.” Complete the task.
2. Open **Decide closure or further work**. Check the confirmed findings, sale status `suspended`, and the two accepted send outcomes. Select **Close incident** and enter “The affected listing is suspended and both simulated notices were accepted.” Complete the task.
3. In Operate, return to the original A instance. Check **Verify B outcome and recorded review**, then **Closure authorised in B**. A should show **Completed**, with the same `incidentId` and `closureVerified = true`.

See the [demo plan](../docs/meeting-notes.md#monday-demo-plan) for the speaking order and [test evidence](../docs/operational-traceability.md) for the checked paths.

## Repeat a run or handle a problem

- **Fresh run.** Stop both workers with **Ctrl+C**. From the practice installation, run `./c8run stop`. Rename `demo-practice` to keep the previous run, then repeat the setup with a fresh folder. A new SQLite file starts with `PROD-01` available again.
- **Report already belongs to a saved case.** Find the original case in Operate, or start a new A case with a unique report reference. Use that exact reference when publishing the producer reply.
- **Record clarification needed.** A could not identify the product. For the straight-through run, use a fresh report reference and `PROD-01`.
- **Record failed restriction and urgent action.** On the suspension Form, the approval must cover the exact listing, `PROD-01`. The recovery Form records the failure. B can still handle urgent communication, with containment outstanding.
- **Resolve issue before retrying.** Check the worker output and the active step in Operate. The B worker retries while Camunda catches up with the completion audit record.

## Other test cases

- To simulate a failed send for `CUS-02`, use `BRFN_NOTIFICATION_SCENARIO=mixed` before starting the B worker on a fresh run. Unresolved follow-up keeps the case open.
- To test a targeted repeat after changed findings, choose **Investigation then communication** at the first B review. Put `Investigation: Recheck the batch evidence.`, `Communication: Send the updated advice.`, and `Recipients: CUS-02` on separate lines in **Requested work**. When A gets the case back, update the findings and mark the requested investigation complete. On the second B visit, only `CUS-02` should be due a repeat notice. Both original outcomes stay in the case history.

Run the component checks from the repository root:

```zsh
(cd demo/b && npm test)
BRFN_B_DATABASE_DIR="$PWD/demo/b/database" python3 -B -m unittest discover -s demo -v
```
