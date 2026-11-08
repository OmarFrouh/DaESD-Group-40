# Strategic enterprise model

These notes describe [Hakim’s current strategic BPMN](https://github.com/OmarFrouh/DaESD-Group-40/blob/e6defce67e60caf97f2601135f5a34a349ed1908/models/strategic.bpmn). The tutor asked us to make the connections between processes clearer after the [PR #30 version](https://github.com/OmarFrouh/DaESD-Group-40/blob/05a2f5160aa0e77ac2d26ea72c172541743f0ad6/models/strategic.bpmn). [Riyad revised the model first](https://github.com/OmarFrouh/DaESD-Group-40/commit/9fba41101f5b79ea03065005b78ccb5fda216dcb), then [Hakim updated it on main](https://github.com/OmarFrouh/DaESD-Group-40/commit/e6defce67e60caf97f2601135f5a34a349ed1908). The group review is still open in [S2-01](https://omarfrouh.atlassian.net/browse/DESD40-19).

## Development responsibilities

All four members developed the original strategic BPMN together from the agreed enterprise analysis. Omar handled editing and publication as organiser. The table records the Sprint 1 split.

| Member | Strategic BPMN contribution |
| --- | --- |
| Omar | Enterprise overview, participants and responsibilities; catalogue management and customer browsing (P01-P02). |
| Riyad (Allel) | Ordering, payments, commission and producer settlements (P03-P05). |
| Isam | Quality incidents: reporting, investigation, containment, traceability, customer communication and resolution (P06). |
| Hakim | Food miles, surplus offers, waste reduction and community content (P07-P09). |

Omar is coordinating the Sprint 2 review. Hakim developed the SD and Isam developed the SR. Isam leads operational A and Hakim leads operational B.

## What the current diagram shows

The BRFN pool has two lanes: **Order coordination** and **Enterprise support**. Customers and local producers have their own pools. Payment and certification services are shown as external participants. Dashed message flows show exchanges between pools. Solid sequence flows stay within a participant’s process.

| Process | What is shown | Requirements |
| --- | --- | --- |
| P01 and P08 | A producer update starts **Manage listings, availability & surplus offers**. Certification claims and verification results go to and from the certification service. | ER2, ER3, ER5, ER9, ER11, ER13 |
| P02 and P03–P04 | **Browse and purchase** sends a purchase request to **Coordinate order and payment**. BRFN exchanges messages with the payment service, returns the purchase result to the customer and sends the paid order to the producer. The producer’s path ends when the order is ready for collection or delivery. | ER3–ER7, ER9, ER14 |
| P05 | A weekly timer starts **Settle producer payments**. The producer receives a payment or statement, and the BRFN path ends with payments recorded. | ER7, ER8, ER14 |
| P06 | **Quality report received** starts **Manage quality incidents**. BRFN requests information from the producer, receives the response and can send an affected-customer notice. The path ends at **Incident closed**. | FR1–FR14, supporting ER9 |
| P07 | **Report needed** starts **Report food miles**. The model leaves the requester and schedule open. | ER10 |
| P09 | A producer sends recipes, guidance or farm stories. BRFN publishes the content for customers. | ER12 |

Process and requirement IDs come from the [business analysis](business-analysis.md). The case covers a 20-mile radius from Bristol city centre. The preparation lead time is at least 48 hours and constrains the order arrangements.

The checkout notes distinguish the initial purchase request from the later customer confirmation. BRFN creates the order records before submitting payment. Only successful payment leads to order confirmation, stock changes and release to the producer. The diagram ends at readiness for collection or delivery.

Catalogue availability supports browsing and checkout. Paid order records support weekly settlements and incident tracing. Containment may restrict further sales. These are information relationships. The weekly timer and incident report each start their own work.

## P06 responsibilities and open decisions

Only P06 is selected for detailed implementation. The [functional scope](functional-scope.md) defines the following responsibilities inside the collapsed activity:

- **A: investigation and appropriate product containment (FR1-FR8), led by Isam.** Accept customer, producer or administrator reports; record the incident; identify product, producer and orders; obtain producer evidence; assess risk and possible customer impact; support no-risk closure subject to agreed authority; temporarily suspend further sale for a confirmed issue where appropriate.
- **B: customer communication and authorised resolution (FR9-FR14), led by Hakim.** Identify affected recipients, send appropriate notices, record each outcome including failures, support alternative/manual follow-up and coordinate authorised review after required actions. The authorised representative decides closure or further action.

A passes to B when customers could be affected; confirmed risk is not a prerequisite. Further investigation returns to A; communication remains in B. If both are requested, investigate first and return to B for outstanding communication and review. Preserve the same incident history and completed notification results; returns do not automatically resend notices. Missing evidence or failed lookups are not no-risk findings. A later no-risk finding does not bypass outstanding work or required review. These routes are encapsulated, not explicitly drawn on the strategic canvas.

Staff assignments and permissions, suspension criteria, early no-risk closure/review authority, affected-order status filters, response deadlines, failed-contact policies, reinstatement and technical handover remain unresolved. Proposed seeded data and notification simulations are not new approvals. P07's inputs, recipient and timing; P08's authorship, approval and relationship to preparation lead time; and P09's moderation responsibility also remain unspecified. No additional notification, logistics, mapping or payout provider is assumed.

## Checks and pending fixes

The exact GitHub file passed the BPMN XML schema check and opened in a local bpmn-js preview with zero import warnings. The pools, labels and handovers were visible. This was a rendering check for the strategic model. The group walkthrough and approval are pending.

| Open finding | Proposed update |
| --- | --- |
| **Quality report received** has no incoming report message on the canvas. The model notes already name customer, producer and administrator intake. | Show one external report handover and keep the other intake routes in the notes. |
| The weekly settlement note is visible, but the file has no association attaching it. The embedded notes say it is attached to **Coordinate order and payment**. | Attach the note where the relationship is easiest to read and align the embedded description with the diagram. |
| The 20-mile scope is in the business analysis and absent from the diagram. | Add a short scope note. |
| The BPMN's embedded documentation says “See final-draft-notes.md”. That file is absent from main. | Remove the old reference or point it to the existing strategic model notes. |

## Sprint 1 review history

The 25 October scope cross-check compared the scope at [9b072a6](https://github.com/OmarFrouh/DaESD-Group-40/commit/9b072a629d89225d161107d0fc11894864fd8eff) with the preceding model at [066473b](https://github.com/OmarFrouh/DaESD-Group-40/commit/066473bc9468982068a0deb0d663b3437525d939). Riyad approved the coordination correction in [PR #22](https://github.com/OmarFrouh/DaESD-Group-40/pull/22), where Isam recorded [his confirmation](https://github.com/OmarFrouh/DaESD-Group-40/pull/22#issuecomment-6400993565). Riyad also approved the wording corrections in [PR #23](https://github.com/OmarFrouh/DaESD-Group-40/pull/23).

Hakim approved rationale/A in [PR #24](https://github.com/OmarFrouh/DaESD-Group-40/pull/24); Isam approved B in [PR #25](https://github.com/OmarFrouh/DaESD-Group-40/pull/25). Both are merged. Riyad's [combined check](https://github.com/OmarFrouh/DaESD-Group-40/issues/11#issuecomment-6401984028) at `e2fe253` found no substantive coverage or routing mismatch. He recorded a four-person walkthrough on 25 October with no additional issues and approved the reconciled records at `52b9d53` in [PR #28](https://github.com/OmarFrouh/DaESD-Group-40/pull/28), now merged. Later approval-record changes in #26/#27 are preserved and were outside that reviewed commit.

These checks cover the Sprint 1 versions. Sprint 2 findings are listed above.

## Sources and attribution

- *Case Study - v2*, Bristol Regional Food Network - Digital Marketplace, pp1-2.
- *Task 1 - Use Cases*, pp1-3; selected UC3 on p3.
- Current supplied *UFCFTR-30-3 Task 1 assessment brief* (`UFCFTR-30-3_Task_1_.pdf`), PDF p3 (strategic model requirements) and PDF p12 / printed p14 (Sprint 1 rubric).
- Repository [business analysis](business-analysis.md), [functional scope](functional-scope.md) and [decision notes](meeting-notes.md).
- [OMG BPMN 2.0.2 specification and schemas](https://www.omg.org/spec/BPMN/2.0.2/).

Generative AI assisted the PR #30 simplification, XML editing, layout and checking, following the group's stated tutor permission. The group remains responsible for understanding, explaining and accurately acknowledging that assistance.
