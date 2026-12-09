# UC3 operational traceability

The [Business Analysis and Scope](Business-Analysis-and-Scope.pdf) places UC3 under P06 and defines the boundary between [A](../models/operational-a.bpmn) and [B](../models/operational-b.bpmn). The [strategic BPMN](../models/strategic.bpmn) shows it as `Resolve`, and the [combined UC3 SD/SR](../models/strategic_sd-sr.txt) records the stakeholder dependencies (`D01–D16`) and rationale.

| Requirement | Current SD | Current SR | Operational model |
| --- | --- | --- | --- |
| FR1–FR2. Report and record a concern | D01–D04 | A-T1 | In A, customer and producer messages enter through `ExternalReport`. The administrator uses `RegisterReport`. `OpenIncident` creates or loads the incident. |
| FR3–FR5 and ER9. Trace product, producer and orders | D06, D08 | A-R1, A-T15 | A uses `FindProduct`, `FindProducer` and `FindOrders`. An empty result and a failed lookup are recorded separately. |
| FR6. Request producer evidence | D05 | A-T2, A-R2, A-T13, A-T14 | A uses `EvidenceReview`, `SendProducer`, `ProducerReply` and `SaveProducerEvidence_Operation` to manage the request and retain evidence or outstanding work. |
| FR7. Assess risk, escalate or review no-risk closure | D04, D08, D10 | A-T3, A-T4, A-T10–A-T12 | A routes through `Assess`, `SaveAssessment` and `CallB` when customers could be affected. `EarlyReview` defaults to `reviewInA`, closing eligible no-risk cases directly after authorised review. |
| FR8. Restrict sales where appropriate | D07, D15, D16 | A-T6–A-T9 | A uses `ApproveRestriction`, `Restrict` and `RecordRestrictionFailure` to record the decision, listing scope and actual sale status. |
| FR9. Identify affected recipients | D08, D09 | B-T2, B-T3, B-R1 | B uses `AssessCommunication` to group eligible order links by customer. `RecordNoRecipients` saves a valid zero result for review. |
| FR10–FR11. Send notices and record outcomes | D09, D10, D12 | B-T4–B-T7, B-T11 | B uses `PrepareCommunication` and `SendAndRecord` to prepare targeted notices and save each outcome. Simulator acceptance records sending. B-T11 describes the separate check for successful contact evidence. |
| FR12. Follow up failed notices | D11 | B-G6, B-T9, B-T10, B-T20 | B uses `FollowUpContact` and `RecordFollowUp` to track alternative or manual contact and keep unresolved work open. |
| FR13–FR14. Review, close or request further action | D12–D14 | B-T1, B-T12, B-T16–B-T19, A-T5 | B uses `AssembleReview`, `AuthorisedReview` and `ValidateAndSaveReview`. Communication-only work stays in B. A uses `ValidateBOutcome` to check the saved result and `Reload` to carry further investigation back to the same incident. |

The [A worker](../brfn-system/a/workers/run_a_worker.py) handles the automated A and producer-reply steps using [A's workflow logic](../brfn-system/a/workers/functionality_a.py). The [B workers](../brfn-system/b/workers) handle recipient selection, notification, follow-up and review. The [system setup guide](../brfn-system/README.md) covers the cross-platform launcher (`start_demo.py`), forms and shared SQLite configuration.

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

The [Business Analysis and Scope](Business-Analysis-and-Scope.pdf) (section 5) records the five agreed Sprint 3 policies. Policies 1 (A side), 2, 4 and 5 are implemented in `main`; Policy 3 (order eligibility beyond `fulfilled`) and Policy 1 (B side) are designed for Task 2 in [Task 2 readiness](task-2-readiness.md).

See [traceability](https://omarfrouh.atlassian.net/browse/DESD40-25) and [demo review](https://omarfrouh.atlassian.net/browse/DESD40-33) in Jira for task status.

## Sprint 3 Python restart check

On Camunda 8 Run 8.10.9, A handed the incident to B. We stopped B before submitting **Prepare targeted message**. Camunda saved the form and held the case at **Send notices and save each outcome**. No notices were recorded while B was offline.

After restart, B resumed the same case and recorded exactly two simulated sends. The simulator accepted the notice for CUS-01 covering ORD-01 and ORD-02, and the notice for CUS-02 covering ORD-03. The authorised review recorded revision 11. A checked that review and closed the incident at revision 12. The [restart check](../brfn-system/scripts/verify_worker_restart.py) runs this sequence on a dedicated Camunda instance.

In a second run, the simulator accepted CUS-01's notice and failed CUS-02's. Staff recorded unsuccessful follow-up. B declined closure and left the incident open. In a separate combined-return run, B requested further investigation and a new notice for CUS-02. A saved the changed findings on the same incident. B kept both original attempts and sent the updated notice only to CUS-02 for ORD-03. A verified the second review and closed the case.

The zero-recipient run saved its lookup result and reached authorised review without recording a send. A verified the review and closed the case. We also stopped B under the demo supervisor and checked that it started a new B process while A kept running against the same Camunda deployment and SQLite file.

The Python migration passed 71 tests before the launcher checks. GitHub main after [PR #42](https://github.com/OmarFrouh/DaESD-Group-40/pull/42) passed 74. The 25 isolated B diagnostics also passed, covering recipient lookup, notice outcomes, interrupted and unknown sends, review authority, stale revisions and work returned for a targeted resend.

The macOS launcher was checked with a fresh Camunda installation, both deployed models and all 23 forms. Reopening it reused the same workers and SQLite file, and Tasklist and Operate responded on the selected port. The earlier rehearsal database remained available in its own folder.

### Local follow-up after PRs 41 and 42

The local suite passed 77 Python tests. The new checks cover correcting a blank producer question, selecting a pending request when an earlier request was answered, and retaining simulator settings when a rehearsal is reopened. On Camunda 8 Run 8.10.9, the restart check submitted a blank question through the API, supplied the missing question in recovery, published the reply and continued the same case. B restarted during the notice handover, recorded exactly two simulated sends and saved the authorised decision. A verified closure at revision 12. Run the [restart check](../brfn-system/scripts/verify_worker_restart.py) with `--supervised --recover-blank-questions` on a dedicated Camunda instance.

The ordinary producer reply path also passed a second live A/B restart run. The Camunda setup probe and all 25 isolated B diagnostics passed again.

## Sprint 3 independent Windows verification, 6 December 2026

This pre-freeze run used a clean Windows checkout of `d2057f6`, which includes the [A reporter loop](https://github.com/OmarFrouh/DaESD-Group-40/pull/44) and [B design update](https://github.com/OmarFrouh/DaESD-Group-40/pull/47). A dedicated Camunda 8 Run 8.10.9 installation ran the cases with fictional data. The checks completed native user tasks through the authenticated local API and read back process state and SQLite records. [Independent checks](https://omarfrouh.atlassian.net/browse/DESD40-42)

| Check | Result |
| --- | --- |
| BPMN and Forms | Both models passed BPMN 2.0 schema validation and imported without viewer warnings. A has 20 Forms and 15 job types. B has 4 Forms and 7 job types. B's BPMN and all four Forms matched the manifest digests. |
| Windows unit test command on `main` | A passed 27 tests. The B run reported six `WinError 32` errors during SQLite fixture cleanup, and the combined command stopped. Running the two remaining suites separately passed all 11 B review and 9 demo-script tests. |
| Local Camunda and B diagnostics | The connection and native completion audit checks passed. All 25 scenarios passed across communication (7), notification (7), review (7) and feedback (4). The isolated revisit diagnostics use a saved A test record. |
| Worker fixes in PR #46 | Applied the PR to an independent copy of `d2057f6`. All 84 unit tests passed on Windows. A native B recovery check started with revision 3, reloaded repaired revision 4 after the recovery note, reset the acknowledgement, and reached notice preparation. These are candidate results. [PR #46](https://github.com/OmarFrouh/DaESD-Group-40/pull/46) |

| Sprint 3 live path | Observed result on `d2057f6` |
| --- | --- |
| 1. Confirmed and suspended, with reporter outcome | A `2251799813688720` called B `2251799813688997`. B recorded two simulated acceptances and saved the authorised review at revision 11. A verified closure at revision 12 and saved the reporter outcome and producer suspension notice. |
| 2. Early closure in A with linked follow-up | With `reviewInA` explicitly enabled, A `2251799813690393` closed without calling B and saved `closedNoRiskInA`. A `2251799813690593` registered a new incident linked to the original closed case. The joint launcher still uses the default `pending` policy. |
| 3. Confirmed closure without suspension | A `2251799813690716` left the listing available. B `2251799813690955` recorded sending, refused closure and reopened review. SQLite kept the incident open with no saved closure decision. The approved-without-suspension path still requires the policy implementation. |
| 4. Failed notice and targeted resend | B `2251799813691598` blocked closure after CUS-02's failed send and unsuccessful follow-up. A `2251799813691347` saved revised findings with the exact `fulfilsWork` link. B `2251799813692101` kept both original attempts and recorded one new accepted attempt for CUS-02 and ORD-03 on the same incident. B remained at `FollowUpContact` for the earlier failed attempt. The test verified the targeted send and the outstanding work. |
| 5. Successful lookup with zero recipients | A `2251799813689207` saved a successful lookup with no matches and called B `2251799813689421`. B saved the zero-recipient assessment and authorised closure. A verified the review and closed the same incident with zero notification attempts. |
| 6. Missing producer evidence with owner and deadline | A `2251799813691128` released the producer wait, saved the reason and kept `contactProducer` outstanding. The case remained open. The evidence release did not capture both an owner and a deadline. |
| 7. Recovery repair and reload | Isolated B `2251799813690322` received a stale revision. Completing the recovery Form returned the case to recovery with `staleRevision`. The PR #46 test above separately verified the repaired reload. |
| 8. B worker restart | The run for path 1 stopped B after targeting and submitted the native Form while B was offline. The queued send had zero attempts. After startup, B completed the same child with exactly two terminal operations. The check used direct stop/start on Windows. |

At `d2057f6`, the freeze gate remained open. Path 2 exercised the opt-in early-closure setting. Paths 3 and 6 reproduced the baseline limits. Path 7 reproduced the baseline recovery loop and verified the repair separately with PR #46. The final Windows results are recorded below. The sprint plan tracks the macOS rerun separately. [B worker guide](../brfn-system/b/workers/README.md#local-checks)

## Sprint 3 final independent Windows verification, 6 December 2026

A clean checkout of `5df8773` included the [A gateway changes in PR #50](https://github.com/OmarFrouh/DaESD-Group-40/pull/50), the [producer-wait Form fix in PR #51](https://github.com/OmarFrouh/DaESD-Group-40/pull/51) and the [i* and BPMN documentation updates in PR #53](https://github.com/OmarFrouh/DaESD-Group-40/pull/53). A fresh dedicated Camunda 8 Run 8.10.9 instance ran the cases with fictional data and separate SQLite fixtures. Native tasks were completed through the authenticated local API. Results were checked against process state and saved records.

| Check | Confirmed result |
| --- | --- |
| Windows unit suites | 88 passed with `python brfn-system/run_demo.py test` (30 A, 37 B, 12 B review, 9 demo scripts). |
| Engine and native completion | `doctor.py` passed the connection and audit checks. The setup probe verified the audit entry for a native completion by `demo`. |
| B diagnostic scenarios | 25 of 25 passed (7 communication, 7 notifications, 7 review, 4 feedback). The isolated revisit probes supply a saved A test record. |

| Sprint 3 live path | Observed result on `5df8773` |
| --- | --- |
| 1. Confirmed and suspended, with reporter outcome | A `2251799813689226` called B `2251799813689477`. B recorded two simulated acceptances and returned the authorised review at revision 9. A verified it, closed the same incident at revision 10 and saved the reporter outcome and producer suspension notice. |
| 2. Early closure in A with linked follow-up | A `2251799813689664` closed under the default `reviewInA` policy without calling B and recorded `closedNoRiskInA`. A `2251799813689882` registered a new incident linked to the original, which remained closed. |
| 3. Confirmed closure without suspension | A `2251799813690008` saved an authorised `notSuspended` decision with a reason for `PROD-01` and its actual status `available`. B `2251799813690250` authorised closure and returned revision 8. A verified the review and closed the case while the listing remained available. |
| 4. Failed notice and targeted resend | B `2251799813690682` refused closure with CUS-02's failed contact unresolved. A `2251799813690435` saved revised findings linked to the exact `furtherWorkRef`. B `2251799813691155` retained both original attempts and saved one new accepted send to CUS-02 for ORD-03. The same incident remained open with follow-up outstanding. |
| 5. Successful lookup with zero recipients | A `2251799813691260` saved `noMatches`. B `2251799813691507` saved the zero-recipient assessment and authorised closure. A verified it and closed the case with zero notification attempts. |
| 6. Missing producer evidence with owner and deadline | The Form for A `2251799813691679` exposed both follow-up fields. Releasing the wait saved the reason, owner `Demo A investigator` and deadline `2026-12-08`. The incident stayed open with `contactProducer` outstanding. |
| 7. Recovery repair and reload | An isolated B instance `2251799813691909` reported `staleRevision` after receiving revision 3 with a repaired revision 4 already in SQLite. The native recovery task reloaded revision 4 and its handover, cleared the acknowledgement and reached notice preparation. |
| 8. B worker restart | The send job for B `2251799813689015` was queued with zero attempts while B was offline. After restart, the same instance recorded exactly two terminal operations. A `2251799813688751` verified closure and saved the reporter outcome. |

All eight live paths passed. The six joint case fixtures also passed SQLite integrity and foreign-key checks. The independent Windows verification gate is complete for `5df8773`.

## Tutor feedback check, 7 December 2026

These checks ran on `83dd8bf` with the tutor feedback changes applied: form steps in the customer and producer pools, the 24-hour progress update in A, and candidate groups, due dates and priorities on the user tasks. A now has 20 Forms and 16 job types; B is unchanged at 4 Forms and 7 job types, and the standalone `BRFN_ProducerReply` process adds 1 Form and 2 job types (25 Forms and 25 job types in total).

| Check | Result |
| --- | --- |
| Windows unit suites | 100 passed (42 A, including 3 new, 37 B, 12 B review, 9 demo scripts). |
| BPMN import | Operational A and B imported in bpmn-js 17.11.1 with 0 warnings and deployed to Camunda 8 Run 8.10.9. |
| B diagnostic scenarios | 25 of 25 passed (7 communication, 7 notifications, 7 review, 4 feedback). |
| Joint restart check | `verify_worker_restart.py` passed; A verified closure at revision 12. |
| Early closure with linked follow-up | A closed under `reviewInA` without calling B, and a new report registered as a follow-up linked to the closed incident. |
| Progress update | With `reporterUpdateAfter = "PT10S"`, *Update reporter on progress* completed after about 12 seconds while *Review urgency / seek producer evidence* stayed open. One `reporterProgressUpdate` message was saved and the incident revision did not change. |
| Progress update after closure | If the case has already closed when the progress job runs, the job completes without sending a message, so a late timer cannot leave a Camunda incident (unit test). |
| Blank `reporterUpdateAfter` | An instance started with `reporterUpdateAfter = ""` fell back to the 24-hour default: no incident was raised and no progress update was sent while *Review urgency* stayed open. |
| Assignment in Tasklist | *Register concern* showed `brfn-administrators` and the evidence review showed `a-investigators`. *Decide whether to suspend sale* showed `a-containment-approvers`, a 4-hour due date and priority 80. Tasklist does not hide tasks by candidate group, so `demo` could still complete them. |

## Final cross-platform verification, 7–8 December 2026 (`dd08512`)

After merging [PR #58](https://github.com/OmarFrouh/DaESD-Group-40/pull/58) (tutor feedback) and [PR #59](https://github.com/OmarFrouh/DaESD-Group-40/pull/59) (cross-platform `brfn-system/start_demo.py`), the final baseline (`dd08512`) was verified live against Camunda 8 Run 8.10.9 on both Windows and macOS:

| Check | Platform | Result |
| --- | --- | --- |
| Unit suites (`run_demo.py test`) | Windows & macOS | **108/108 passed** on both platforms (42 A, 37 B, 12 B review, 17 scripts). |
| Cross-platform launcher (`start_demo.py --fresh --no-browser`) | Windows & macOS | Extracted Camunda 8.10.9, deployed A, B, `BRFN_ProducerReply` and all 25 Forms, started Worker A and Worker B, verified `--status` and live reopen detection (`exit 0`), and stopped cleanly via `c8run stop`. |
| B diagnostic scenarios (`doctor.py` + `probe.py`) | Windows & macOS | **25/25 passed** (7 communication, 7 notifications, 7 review, 4 feedback) plus native completion audit `setup` probe. |
| Supervised worker restart (`verify_worker_restart.py --supervised --recover-blank-questions`) | macOS | Passed: blank producer question recovered, B killed mid-flight at `SendAndRecord` (0 offline attempts) and respawned by supervisor, verified closure at revision 12 with `reporterOutcome` and `producerSuspensionNotice`. |
| Joint live paths + PR #58 features | macOS (`dd08512`) | Verified `A: 2251799813685360`, `BRFN_ProducerReply: 2251799813685593`, `B: 2251799813685796`: `candidateGroups` on every user task, `priority = 80` and `dueDate` on urgent tasks, non-interrupting `ProgressTimer` (`PT5S`) saving `reporterProgressUpdate` without changing revision, and verified closure with all 3 outbound messages and SQLite integrity `ok`. Also verified empty `BRFN_ProducerReply`, Policy 1-A early closure + linked follow-up, Policy 2 closure without suspension, Policy 4 owner/deadline + B closure block, zero recipients, and mixed failed-send + targeted `CUS-02` resend. |
