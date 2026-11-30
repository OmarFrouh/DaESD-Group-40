# UC3 operational traceability

The enterprise [business analysis](business-analysis.md) places UC3 under P06. The [strategic BPMN](../models/strategic.bpmn) shows it as `Resolve`. The [combined UC3 SD/SR](../models/strategic_sd-sr.txt) records who depends on whom and why the work is needed, and the [agreed scope](functional-scope.md) sets the boundary between [A](../models/operational-a.bpmn) and [B](../models/operational-b.bpmn).

| Requirement | Current SD | Current SR | Operational model |
| --- | --- | --- | --- |
| FR1–FR2. Report and record a concern | D01–D04 | A-T1 | In A, customer and producer messages enter through `ExternalReport`. The administrator uses `RegisterReport`. `OpenIncident` creates or loads the incident. |
| FR3–FR5 and ER9. Trace product, producer and orders | D06, D08 | A-R1, A-T15 | A uses `FindProduct`, `FindProducer` and `FindOrders`. An empty result and a failed lookup are recorded separately. |
| FR6. Request producer evidence | D05 | A-T2, A-R2, A-T13, A-T14 | A uses `EvidenceReview`, `SendProducer`, `ProducerReply` and `SaveProducerEvidence_Operation` to manage the request and retain evidence or outstanding work. |
| FR7. Assess risk, escalate or review no-risk closure | D04, D08, D10 | A-T3, A-T4, A-T10–A-T12 | A routes through `Assess`, `SaveAssessment` and `CallB` when customers could be affected. `EarlyReview` is available under an agreed policy. The default leaves an eligible no-risk case open for review. |
| FR8. Restrict sales where appropriate | D07, D15, D16 | A-T6–A-T9 | A uses `ApproveRestriction`, `Restrict` and `RecordRestrictionFailure` to record the decision, listing scope and actual sale status. |
| FR9. Identify affected recipients | D08, D09 | B-T2, B-T3, B-R1 | B uses `AssessCommunication` to group eligible order links by customer. `RecordNoRecipients` saves a valid zero result for review. |
| FR10–FR11. Send notices and record outcomes | D09, D10, D12 | B-T4–B-T7, B-T11 | B uses `PrepareCommunication` and `SendAndRecord` to prepare targeted notices and save each outcome. Simulator acceptance records sending. B-T11 describes the separate check for successful contact evidence. |
| FR12. Follow up failed notices | D11 | B-G6, B-T9, B-T10, B-T20 | B uses `FollowUpContact` and `RecordFollowUp` to track alternative or manual contact and keep unresolved work open. |
| FR13–FR14. Review, close or request further action | D12–D14 | B-T1, B-T12, B-T16–B-T19, A-T5 | B uses `AssembleReview`, `AuthorisedReview` and `ValidateAndSaveReview`. Communication-only work stays in B. A uses `ValidateBOutcome` to check the saved result and `Reload` to carry further investigation back to the same incident. |

The [A worker](../demo/a/workers/run_a_worker.py) handles the automated A steps using [A’s workflow logic](../demo/a/workers/functionality_a.py). The [B workers](../demo/b/workers) handle recipient selection, notification, follow-up and review. The [demo setup](../demo/README.md) covers the macOS launcher, forms and shared SQLite configuration.

## Handover

A starts `BRFN_FunctionalityB` from `CallB` and maps `incidentId`, `incidentRevision`, `handoverMode` and `handover`. B returns `bResult` and the saved `incidentRevision`, which A receives as `returnedRevision`. A checks the reference, incident, revision and stored decision or work request. For combined work, A records the new investigation with the exact `fulfilsWork` link before B revisits communication. The earlier attempts stay in the record.

## Local Camunda checks, 15 November 2026

Camunda 8 Run 8.10.9 deployed both BPMNs with 23 Forms. The A suite passed 19 tests and the B suite passed 101. A and B shared a SQLite file in each run. The final closure and targeted resend runs started with a fresh seed. Authenticated Camunda API calls completed the user tasks and the checks compared the saved case and process states.

| Case | A process instance | Result |
| --- | --- | --- |
| Confirmed issue | `2251799813693196` | Closed at revision 12 after A verified B’s saved authorised review. |
| Changed findings and targeted repeat | `2251799813691989` | Closed at revision 18. Both original attempts remained. Only CUS-02 received a repeat attempt, for ORD-03. |
| Failed notice with unresolved follow-up | `2251799813690382` | Closure refused. The case remained open at revision 19. |
| Successful lookup with zero recipients | `2251799813691468` | Reviewed and closed at revision 9 with zero notice attempts. |

With the original worker, withholding the completion audit record for 17 seconds sent the notice to recovery. In the final targeted case, the same delay was applied to the notice and authorised review. Each job retried once and completed using the matching audit record. An earlier delayed run passed B’s checks but timed out while A waited for its return job. A fresh run completed the return and closure.

The 15 November runs used two demo policies that allow accepted sending. [PR #37](https://github.com/OmarFrouh/DaESD-Group-40/pull/37) records the tested A/B build and results. The traceability table above describes the later model revisions.

## Sprint 3 TypeScript and setup checks

The TypeScript workers ran from `demo/` and used the same SQLite file. In that implementation, all 120 component tests passed. The four joint Camunda cases reproduced the earlier outcomes, including the targeted repeat notice to CUS-02 and blocked closure when required follow-up remained open.

From a fresh Camunda 8 Run 8.10.9 setup, we deployed both workflows with all 23 Forms and ran the confirmed case through Tasklist. Operate showed B receive the same incident and A verify the returned decision before closing it. SQLite recorded one case, two accepted simulated sends and an authorised review. [Combined tests](https://omarfrouh.atlassian.net/browse/DESD40-39) · [Setup checks](https://omarfrouh.atlassian.net/browse/DESD40-41)

## Agreed policy and current demo

The [Sprint 3 policy record](functional-scope.md#sprint-3-policy-decisions-and-implementation-status) lists the team’s decisions and the work still to implement. The current demo uses fulfilled orders, the existing suspension check and simulated notices. The assessment use of the fictional catalog and notification simulator remains subject to tutor confirmation.

See [traceability](https://omarfrouh.atlassian.net/browse/DESD40-25) and [demo review](https://omarfrouh.atlassian.net/browse/DESD40-33) in Jira for task status.

## Sprint 3 Python restart check

On Camunda 8 Run 8.10.9, A handed the incident to B. We stopped B before submitting **Prepare targeted message**. Camunda saved the form and held the case at **Send notices and save each outcome**. No notices were recorded while B was offline.

After restart, B resumed the same case and recorded exactly two simulated sends. The simulator accepted the notice for CUS-01 covering ORD-01 and ORD-02, and the notice for CUS-02 covering ORD-03. The authorised review recorded revision 11. A checked that review and closed the incident at revision 12. The [restart check](../demo/scripts/verify_worker_restart.py) runs this sequence on a dedicated Camunda instance.

In a second run, the simulator accepted CUS-01's notice and failed CUS-02's. Staff recorded unsuccessful follow-up. B declined closure and left the incident open. In a separate combined-return run, B requested further investigation and a new notice for CUS-02. A saved the changed findings on the same incident. B kept both original attempts and sent the updated notice only to CUS-02 for ORD-03. A verified the second review and closed the case.

The zero-recipient run saved its lookup result and reached authorised review without recording a send. A verified the review and closed the case. We also stopped B under the demo supervisor and checked that it started a new B process while A kept running against the same Camunda deployment and SQLite file.

The Python migration passed 71 tests before the launcher checks. GitHub main after [PR #42](https://github.com/OmarFrouh/DaESD-Group-40/pull/42) passed 74. The 25 isolated B diagnostics also passed, covering recipient lookup, notice outcomes, interrupted and unknown sends, review authority, stale revisions and work returned for a targeted resend.

The macOS launcher was checked with a fresh Camunda installation, both deployed models and all 23 forms. Reopening it reused the same workers and SQLite file, and Tasklist and Operate responded on the selected port. The earlier rehearsal database remained available in its own folder.

### Local follow-up after PRs 41 and 42

The local suite passed 77 Python tests. The new checks cover correcting a blank producer question, selecting a pending request when an earlier request was answered, and retaining simulator settings when a rehearsal is reopened. On Camunda 8 Run 8.10.9, the restart check submitted a blank question through the API, supplied the missing question in recovery, published the reply and continued the same case. B restarted during the notice handover, recorded exactly two simulated sends and saved the authorised decision. A verified closure at revision 12. Run the [restart check](../demo/scripts/verify_worker_restart.py) with `--supervised --recover-blank-questions` on a dedicated Camunda instance.

The ordinary producer reply path also passed a second live A/B restart run. The Camunda setup probe and all 25 isolated B diagnostics passed again.
