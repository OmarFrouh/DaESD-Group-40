# Strategic enterprise model

These notes describe the [strategic BPMN](../models/strategic.bpmn). The tutor asked us to make the connections between processes clearer after the [PR #30 version](https://github.com/OmarFrouh/DaESD-Group-40/blob/05a2f5160aa0e77ac2d26ea72c172541743f0ad6/models/strategic.bpmn). [Riyad made an earlier revision](https://github.com/OmarFrouh/DaESD-Group-40/commit/9fba41101f5b79ea03065005b78ccb5fda216dcb), followed by [Hakim’s update](https://github.com/OmarFrouh/DaESD-Group-40/commit/e6defce67e60caf97f2601135f5a34a349ed1908). [S2-01](https://omarfrouh.atlassian.net/browse/DESD40-19) records the completed Sprint 2 review. [DESD40-59](https://omarfrouh.atlassian.net/browse/DESD40-59) tracks the Sprint 3 policy work.

## Development responsibilities

All four members developed the original strategic BPMN together from the agreed enterprise analysis. Omar handled editing and publication as organiser. The table records the Sprint 1 split.

| Member | Strategic BPMN contribution |
| --- | --- |
| Omar | Enterprise overview, participants and responsibilities; catalogue management and customer browsing (P01-P02). |
| Riyad (Allel) | Ordering, payments, commission and producer settlements (P03-P05). |
| Isam | Quality incidents: reporting, investigation, containment, traceability, customer communication and resolution (P06). |
| Hakim | Food miles, surplus offers, waste reduction and community content (P07-P09). |

Hakim developed the SD and Isam developed the SR. Omar and Hakim work on operational A, and Isam and Riyad work on operational B. Both pairs will review the shared build.

## What the current diagram shows

The BRFN pool groups work into **Order coordination**, **Producer submissions**, **Quality incidents**, and **Settlement and reporting**. The overview shows the key exchanges with customers, producers, and the payment and certification services. The collapsed stages provide more detail on producer submissions and quality incidents.

| Process | What is shown | Requirements |
| --- | --- | --- |
| P01, P08 and P09 | **Handle producer submissions** receives a listing update or a community submission. Open the stage to see the exclusive gateway. Certification applies to relevant listing claims. | ER2, ER3, ER5, ER9, ER11–ER13 |
| P02 and P03–P04 | The customer browses before sending the purchase request that starts **Coordinate order and payment**. The overview shows the payment request and result and the paid order sent to the producer. The stage notes cover the customer outcome and producer preparation. | ER3–ER7, ER9, ER14 |
| P05 | A weekly timer starts **Settle producer payments**. The producer receives a payment or statement, and the BRFN path ends with payments recorded. | ER7, ER8, ER14 |
| P06 | **Report received** starts **Manage quality incidents**. The overview shows a quality report, producer evidence and an affected-customer notice. Open the stage to see how A and B act on the same incident and when it can close. | FR1–FR14, supporting ER9 |
| P07 | **Report needed** starts **Report food miles**. The model leaves the requester and schedule open. | ER10 |

Process and requirement IDs come from the [business analysis](business-analysis.md). The case covers a 20-mile radius from Bristol city centre. The preparation lead time is at least 48 hours and constrains the order arrangements.

The checkout notes distinguish the initial purchase request from the later customer confirmation. BRFN creates the order records before submitting payment. Successful payment leads to order confirmation, stock changes and release to the producer for preparation.

The **How the processes connect** note shows how catalogue availability informs checkout, how purchase records support weekly settlement and incident tracing, and how incident containment can temporarily restrict catalogue availability.

## P06 responsibilities and open decisions

P06 is the selected area for operational implementation. The [combined UC3 SD/SR](../models/strategic_sd-sr.txt) records the stakeholder dependencies and rationale behind this work. Open **Manage quality incidents** to see the strategic handoff and decision. The [functional scope](functional-scope.md) and the two operational models carry the detailed work:

- **[A: investigation and appropriate product containment](../models/operational-a.bpmn) (FR1–FR8).** Accept customer, producer or administrator reports; record the incident; identify product, producer and orders; obtain producer evidence; assess risk and possible customer impact; support no-risk closure subject to agreed authority; temporarily suspend further sale for a confirmed issue where appropriate.
- **[B: customer communication and authorised resolution](../models/operational-b.bpmn) (FR9–FR14).** Identify affected recipients, send appropriate notices, record each outcome including failures, support alternative/manual follow-up and coordinate authorised review after required actions. The authorised representative decides closure or further action.

A passes to B when customers could be affected; confirmed risk is not a prerequisite. Further investigation returns to A; communication remains in B. If both are requested, investigate first and return to B for outstanding communication and review. Preserve the same incident history and completed notification results; returns do not automatically resend notices. Missing evidence or failed lookups are not no-risk findings. A later no-risk finding does not bypass outstanding work or required review. The drill-down routes the case according to its next required action. The separate operational models show task-level policy, approvals, exceptions and recovery.

The team agreed the direction for early no-risk closure, closure without suspension, eligible orders, missing evidence and failed contact. See the [Sprint 3 policy record](functional-scope.md#sprint-3-policy-decisions-and-implementation-status) for the current demo behaviour and pending changes. Detailed permissions, suspension and reinstatement criteria, and response durations still need definition. The [operational traceability notes](operational-traceability.md) record the tested technical handover. The current local tests use seeded orders and simulated notifications. The group agreed to use clearly labelled fictional data and simulated notices. Tutor confirmation for the assessed demo is pending. P07's inputs, recipient and timing; P08's authorship, approval and relationship to preparation lead time; and P09's moderation responsibility also remain unspecified. No additional notification, logistics, mapping or payout provider is assumed.

## Review and follow-up

Omar and Hakim developed the 22 November revision together for [PR #39](https://github.com/OmarFrouh/DaESD-Group-40/pull/39). Omar reviewed this revision. The [10 November stand-up notes](meeting-notes.md#follow-up-recorded-10-november-2026) record the earlier review. The overview shows the 20-mile radius and the links between business processes. The quality report documentation identifies the senders. Operational A shows the customer and producer messages and the separate administrator start.

The weekly timer and on-demand reporting stay separate. They have different triggers and outcomes.

## Sprint 1 review history

The 25 October scope cross-check compared the scope at [9b072a6](https://github.com/OmarFrouh/DaESD-Group-40/commit/9b072a629d89225d161107d0fc11894864fd8eff) with the preceding model at [066473b](https://github.com/OmarFrouh/DaESD-Group-40/commit/066473bc9468982068a0deb0d663b3437525d939). Riyad approved the coordination correction in [PR #22](https://github.com/OmarFrouh/DaESD-Group-40/pull/22), where Isam recorded [his confirmation](https://github.com/OmarFrouh/DaESD-Group-40/pull/22#issuecomment-6400993565). Riyad also approved the wording corrections in [PR #23](https://github.com/OmarFrouh/DaESD-Group-40/pull/23).

Hakim approved rationale/A in [PR #24](https://github.com/OmarFrouh/DaESD-Group-40/pull/24); Isam approved B in [PR #25](https://github.com/OmarFrouh/DaESD-Group-40/pull/25). Both are merged. Riyad's [combined check](https://github.com/OmarFrouh/DaESD-Group-40/issues/11#issuecomment-6401984028) at `e2fe253` found no substantive coverage or routing mismatch. He recorded a four-person walkthrough on 25 October with no additional issues and approved the reconciled records at `52b9d53` in [PR #28](https://github.com/OmarFrouh/DaESD-Group-40/pull/28), now merged. Later approval-record changes in #26/#27 are preserved and were outside that reviewed commit.

These checks cover the Sprint 1 versions. The Sprint 2 follow-up is recorded above.

## Sources and attribution

- *Case Study - v2*, Bristol Regional Food Network - Digital Marketplace, pp1-2.
- *Task 1 - Use Cases*, pp1-3; selected UC3 on p3.
- Current supplied *UFCFTR-30-3 Task 1 assessment brief* (`UFCFTR-30-3_Task_1_.pdf`), PDF p3 (strategic model requirements) and PDF p12 / printed p14 (Sprint 1 rubric).
- Repository [business analysis](business-analysis.md), [functional scope](functional-scope.md) and [decision notes](meeting-notes.md).
- [OMG BPMN 2.0.2 specification and schemas](https://www.omg.org/spec/BPMN/2.0.2/).

Generative AI assisted with the simplification, XML edits, layout and checks for PR #30. The group reported tutor permission for this use.
