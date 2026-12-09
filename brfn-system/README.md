# Run the UC3 demo in Camunda

Operational A records the complaint, investigates it and decides whether to suspend sales. Operational B prepares customer notices and records the review. A checks B's saved decision before it closes the case.

## Start the system (macOS, Windows, Linux)

Install Python 3.11 or later and download the Camunda 8 Run **8.10.9** ZIP for your OS into **Downloads**. Keep the ZIP there for fresh rehearsals. If you store it elsewhere, set `BRFN_CAMUNDA_ARCHIVE` to its path before starting. [Camunda 8 Run setup](https://docs.camunda.io/docs/self-managed/quickstart/developer-quickstart/c8run/install-start/)

From the repository root, run:

```sh
python3 brfn-system/start_demo.py          # macOS / Linux
python brfn-system/start_demo.py           # Windows (or py -3)
```

The first launch extracts Camunda, seeds SQLite, and deploys Operational A, Operational B, the supporting Producer Evidence Reply process, and all 25 forms. It starts both Python workers and opens Tasklist and Operate in your browser (pass `--no-browser` to skip opening browser tabs). Sign in as `demo` with password `demo`. Keep the worker terminal open while you work.

Run the same command again to reopen the existing rehearsal. For an empty rehearsal, pass `--fresh`:

```sh
python3 brfn-system/start_demo.py --fresh
```

The launcher stores each rehearsal under `brfn-system/.local/launcher` and prints its URLs. A fresh rehearsal gets a separate Camunda installation and SQLite file. To check the current rehearsal and worker status, run `python3 brfn-system/start_demo.py --status`.

For this demo, `PROD-01` starts available for sale and belongs to `SUP-01`. The [seed](database/seed.sql) gives it three fulfilled orders.

| Orders | Customer | Product |
| --- | --- | --- |
| `ORD-01`, `ORD-02` | `CUS-01` | `PROD-01` |
| `ORD-03` | `CUS-02` | `PROD-01` |
| `ORD-04` | `CUS-03` | `PROD-OTHER` |

## Manual setup

On Windows PowerShell, run these from the repository root. Adjust the archive path to match your download.

```powershell
.\brfn-system\scripts\camunda-local.ps1 install -Archive "$HOME\Downloads\camunda8-run-8.10.9-windows-x86_64.zip"
.\brfn-system\scripts\camunda-local.ps1 start
py -3 brfn-system/run_demo.py prepare
py -3 brfn-system/run_demo.py workers
```

Open [Tasklist](http://localhost:18084/tasklist) and [Operate](http://localhost:18084/operate). If Camunda is already running on a different port, pass `--url http://127.0.0.1:PORT/v2` to `prepare`. On macOS with a manually started Camunda instance, use `python3` for the same two Python commands.

## Run one complaint

In Tasklist, open **Processes** and click **Start process** on the **Functionality A** card. On a fresh setup, select **Continue** if Tasklist shows an introduction. If **Register concern** does not open automatically, find it under **Tasks**. Use **Assign to me** on each task when needed, fill in the Form and click **Complete Task**.

### A. Investigate and suspend the listing

| Task | Values for this run |
| --- | --- |
| **Register concern** | **Report reference** `DEMO-A-01`. **Reporter role** Marketplace administrator. **What was reported?** A customer reported a possible broken seal on a food package. **Product reference, if known** `PROD-01`. Supporting information can be left blank. |
| **Review urgency and evidence needed** | Check that the product is `PROD-01` and the producer is `SUP-01`. Tick **Request further information from the producer** and **Wait for the producer reply when appropriate**. Leave the other boxes clear. For **Questions for the producer**, enter “Please check the affected batch for a broken seal.” |
| **Review producer wait or release with gaps** | Leave this task open while the producer replies. Start **BRFN Producer Evidence Reply** in Tasklist (see below) to submit the producer's response and resume A automatically. |
| **Assess findings and customer impact** | Set **Risk finding** to **Confirmed**. Tick **Customers may be affected**. For **Findings and reasons**, enter “The producer confirmed a broken seal. Customers who bought the affected product may be affected.” Leave the investigation-requested-by-B box clear. |
| **Decide whether to suspend sale** | Tick **Approve temporary suspension**. Enter `PROD-01` in **Product reference covered by the decision**. For **Reason for the decision**, enter “Pause sales while affected customers are warned about the confirmed seal defect.” |

When A is waiting for the producer reply, stay in Tasklist, open **Processes**, and click **Start process** on **BRFN Producer Evidence Reply**. Open the **Submit producer evidence reply** task under **Tasks** — it automatically pre-fills the waiting `incidentId`, `reportId`, `producerId`, `requestId` and `requestedQuestions` from SQLite. Review or edit the reply text and click **Complete Task**. The worker saves the reply to `producer_inbox` and publishes `BRFN.ProducerEvidence`, so Operational A resumes automatically at **Assess findings and customer impact**.

For automated scripts or CLI use, `python3 brfn-system/run_demo.py reply DEMO-A-01` (or `py -3` on Windows) remains available with the same report reference and run directory.

In Operate, open **Processes** and click A's **Process Instance Key**. Collapse **Filter** if the key is hidden. **Instance History** shows the completed steps and the active step. Once A reaches **Hand over to B**, click that box, then **Details → Called Process Instance** to open B. Compare the `incidentId` in both instances under **Variables**. A starts B automatically.

### B. Prepare the notice and review the case

1. In Tasklist, open **Prepare targeted message**. Check for **2 customers** and `ORD-01`, `ORD-02`, `ORD-03`. Select **Email** and enter “Please set the affected product aside, do not use it, and wait for further advice.” Complete the task.
2. Open **Decide closure or further work**. Check the confirmed findings, sale status `suspended`, and the two accepted send outcomes. Select **Close incident** and enter “The affected listing is suspended and both simulated notices were accepted.” Complete the task.
3. In Operate, return to the original A instance. Check **Verify B outcome and recorded review**, then **Closure authorised in B**. A should show **Completed**, with the same `incidentId` and `closureVerified = true`.

See [test evidence](../docs/operational-traceability.md) for the checked paths and [Business Analysis and Scope](../docs/Business-Analysis-and-Scope.pdf) for the UC3 scope and policies.

## Repeat a run or handle a problem

- **Resume a paused case.** Run `python3 brfn-system/start_demo.py` again (`python` or `py -3` on Windows). For a manual setup, run `python3 brfn-system/run_demo.py workers` with the original run directory. Open the existing incident in Tasklist or Operate. When B restarts after **Prepare targeted message**, it can use its saved operation IDs to resume sending. Check `worker-B.log` and the notification history for that incident.
- **Fresh run.** Run `python3 brfn-system/start_demo.py --fresh` (`python` or `py -3` on Windows). The previous rehearsal stays in its own folder. For a manual setup, use a separate Camunda installation and pass the same `--run-dir PATH` to each Python command.
- **Report already belongs to a saved case.** Find the original case in Operate, or start a new A case with a unique report reference. Use that exact reference when publishing the producer reply.
- **Restore storage / retry request save.** If the producer question was missing, enter it under **Corrected questions for the producer**, record what you fixed, then retry. A request needs a question. If you did not request evidence, the question field is hidden.
- **Record clarification needed.** A could not identify the product. For the straight-through run, use a fresh report reference and `PROD-01`.
- **Record failed restriction and urgent action.** On the suspension Form, the approval must cover the exact listing, `PROD-01`. The recovery Form records the failure. B can still handle urgent communication, with containment outstanding.
- **Resolve issue before retrying.** Check the worker output and the active step in Operate. The B worker retries while Camunda catches up with the completion audit record.

## Other test cases

- To simulate a failed send for `CUS-02`, run `BRFN_NOTIFICATION_SCENARIO=mixed python3 brfn-system/start_demo.py --fresh` (on Windows PowerShell: `$env:BRFN_NOTIFICATION_SCENARIO='mixed'; python brfn-system/start_demo.py --fresh`). For a manual setup, set `BRFN_NOTIFICATION_SCENARIO=mixed` before starting the workers. Unresolved follow-up keeps the case open. Reopening a rehearsal reuses the simulator scenario and policy settings recorded when its workers first started. For a rehearsal created before this fix, start its workers once with the original settings or use a fresh rehearsal.
- To test a targeted repeat after changed findings, choose **Investigation then communication** at the first B review. Put `Investigation: Recheck the batch evidence.`, `Communication: Send the updated advice.`, and `Recipients: CUS-02` on separate lines in **Requested work**. When A gets the case back, update the findings and mark the requested investigation complete. On the second B visit, only `CUS-02` should be due a repeat notice. Both original outcomes stay in the case history.

Run the component checks from the repository root:

```zsh
python3 brfn-system/run_demo.py test
```

The [joint restart check](scripts/verify_worker_restart.py) exercises a B worker restart on a dedicated local Camunda cluster. It drives native tasks and saves the resulting incident history. Run `python3 brfn-system/scripts/verify_worker_restart.py --help` for its options.
