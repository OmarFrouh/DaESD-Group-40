# UC3 operational traceability

The enterprise [business analysis](business-analysis.md) places UC3 under P06. The [strategic BPMN](../models/strategic.bpmn) shows it as `Resolve`. [SD](../models/strategic-sd.txt) records who depends on whom, [SR](../models/strategic-sr.txt) records why the work is needed, and the [agreed scope](functional-scope.md) sets the boundary between [A](../models/operational-a.bpmn) and [B](../models/operational-b.bpmn).

| Requirement | SD / SR | Operational model and evidence |
| --- | --- | --- |
| FR1–FR2. Report and record a concern | D07, A-T2, R01 | A `ExternalReport` or administrator `RegisterReport` → `OpenIncident`. One saved incident and report per reference. |
| FR3–FR5 and ER9. Trace product, producer and orders | D07, A-T2, R01 | A `FindProduct`, `FindProducer`, `FindOrders`. Distinguish a successful empty lookup from a lookup failure. B uses those linked orders to identify recipients. |
| FR6. Request producer evidence | D07, A-T1 | A `EvidenceReview`, `SendProducer`, `ProducerReply`, `SaveProducerEvidence_Operation`. The reply joins the same saved request. |
| FR7. Assess risk, escalate or review no-risk closure | D07, A-T1, A-T3 | A `Assess`, `SaveAssessment`, `CallB`, `EarlyReview`. Possible customer impact can trigger B before confirmation. An eligible early no-risk case stays open under the default policy. |
| FR8. Restrict sales where appropriate | A-T3 | A `ApproveRestriction`, `Restrict`, `RecordRestrictionFailure`. The shared database holds the decision and actual sale status. |
| FR9. Identify affected recipients | D13, B-T1 | B `AssessCommunication` groups eligible order links by customer. `RecordNoRecipients` saves a valid zero result and goes to review. |
| FR10–FR11. Send appropriate notices and record outcomes | D13, B-T4, B-T5 | B `PrepareCommunication`, `SendAndRecord`. Each attempt records the customer, their order references and the result. Simulator acceptance records sending. B-T7 requires separate evidence of successful contact. |
| FR12. Follow up failed notice | D13, B-T6, B-G3 | B `FollowUpContact`, `RecordFollowUp`. The mixed case targets the failed recipient and keeps unresolved work open. |
| FR13–FR14. Authorised review and closure or further action | D13 supports the evidence, B-T3, B-G1 | B `AssembleReview`, `AuthorisedReview`, `ValidateAndSaveReview`. A `ValidateBOutcome` checks the saved decision. `Reload` carries further investigation back to the same incident. |

A's [worker](../demo/functionality_a.py) handles intake, lookup, evidence, containment and return verification. The B [workers](../demo/b/workers/functionality-b/src) handle recipient selection, notification, follow-up and review. [Setup](../demo/README.md) lists the deployed Forms, shared SQLite file and rehearsal steps.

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

These checks use the two fictional accepted-sending policies. [PR #37](https://github.com/OmarFrouh/DaESD-Group-40/pull/37) merged the tested A/B build and these results. The [Monday plan](meeting-notes.md#monday-demo-plan) uses one confirmed case. The group Tasklist and Operate rehearsal is still due.

## Open decisions for the assessed demo

- Confirm use of the fictional catalog/orders and simulated notification service.
- Agree how to record that suspension was unnecessary. One option is a decision tied to the product, with the authorised actor, reason and actual sale status. The current confirmed-case policy requires saved suspension evidence before closing. Keep the early no-risk policy and eligibility for other fulfilment statuses explicit in the demo.
- Complete the group Tasklist/Operate rehearsal and record peer checks before closing the related Jira work. [Traceability](https://omarfrouh.atlassian.net/browse/DESD40-25) · [Review](https://omarfrouh.atlassian.net/browse/DESD40-33)
