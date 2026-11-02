# Strategic enterprise model

Current follow-up, 2 November 2026: Sprint 1 is complete. Strategic simplification and unresolved implementation decisions are tracked in [S2-01](https://omarfrouh.atlassian.net/browse/DESD40-19). Existing broad A/B approval is unchanged.

Group 40 | S1-03 | Developers: Omar, Riyad (Allel), Isam and Hakim | Editor and publisher: Omar

The [strategic BPMN](../models/strategic.bpmn) was revised locally on 2 November 2026 to reflect the simplified enterprise overview and its final layout refinement. This revision does not record new group or tutor approval. Dr Khoa's agreement to the broad A/B split on 19 October is recorded separately in the [decision notes](meeting-notes.md).

## Development responsibilities

All four members developed the original strategic BPMN together from the agreed enterprise analysis. Omar handled editing and publication as organiser. The existing section responsibilities are retained below; they do not imply that each member has reviewed this revision.

| Member | Strategic BPMN contribution |
| --- | --- |
| Omar | Enterprise overview, participants and responsibilities; catalogue management and customer browsing (P01-P02). |
| Riyad (Allel) | Ordering, payments, commission and producer settlements (P03-P05). |
| Isam | Quality incidents: reporting, investigation, containment, traceability, customer communication and resolution (P06). |
| Hakim | Food miles, surplus offers, waste reduction and community content (P07-P09). |

Each member explains and maintains their section; all four check the connections across the model. Riyad completed the combined review of the preceding model and approved the reconciled Sprint 1 records in [PR #28](https://github.com/OmarFrouh/DaESD-Group-40/pull/28). Those checks are recorded in the review history below. These strategic sections are separate from the detailed model responsibilities: Omar leads SD, Riyad leads SR, Isam leads operational A and Hakim leads operational B. Implementation leads are not enterprise job roles.

## How the revision addresses Khoa's feedback

Khoa's feedback, as reported by the group, was that the previous diagram was too complicated for a strategic model while not detailed enough to be operational. We addressed the mixed level of detail by raising the abstraction consistently across the enterprise.

| Change | Strategic purpose |
| --- | --- |
| Use eight broad activities covering P01-P09; group P03 and P04 as **Manage orders and payments**. | Show major business responsibilities and outcomes without exposing selected checkout steps. |
| Represent P06 as one **Manage quality incidents and customer traceability** activity. | Keep investigation, containment, communication and resolution together at enterprise level. A/B responsibilities, decisions, exceptions and return routes remain documented. |
| Remove data-store cylinders and their data arrows; retain three short dependency notes. | Explain important relationships without repeated information-management detail. Catalogue, accounting and traceability obligations remain requirements. |
| Use three functional lanes and retain the five participants and principal messages. | Make responsibilities and external interactions quick to identify without inventing departments. |
| Align activities and separate customer and payment exchanges. | Improve readability without shrinking labels or removing business coverage. |

A cylinder is a valid BPMN **Data Store** symbol: it represents retained information, not an executable activity. Such symbols can appear in executable processes. Their presence does not make a model operational, and their absence does not make it strategic. We removed them because their repeated symbols and connections added too much detail to this overview, not because they were invalid. The model is explicitly non-executable.

The result remains a business-process overview with valid start-activity-end paths, rather than only a stakeholder map. Detailed requirements are supported by element documentation, the business analysis and the functional scope; they are not all explicitly drawn on the canvas. No operational decomposition is claimed to be implemented here.

## Model structure and notation

The central **BRFN marketplace** pool represents the Bristol Regional Food Network marketplace. Its three lanes group business functions, not departments or assigned staff roles:

- **Products and sales:** P01, P02 and P03-P04.
- **Finance and quality:** P05 and P06.
- **Environment and community:** P07, P08 and P09.

Local food producers, Customers, Payment service and Certification verification service are separate participants. The Customers participant aggregates professionals/families, community group buyers and independent restaurants/cafes. Producers supply product information, prepare orders, provide incident evidence and community content, and receive settlements. Customers discover products, purchase and report concerns; affected customers receive notices. The two external services support payment and conditional certification verification.

All eight activities are native collapsed BPMN subprocesses, with consistent **+** markers. Their internal operational flow is intentionally not included. Solid sequence flows stay within the marketplace; dashed message flows connect separate participants. The three short text notes use associations to explain business dependencies, not work order or data architecture.

Each start-activity-end path represents independent business initiation, rather than eight compulsory steps in one marketplace journey. Browsing need not lead to purchase; quality reports can arrive independently of checkout. P05 has a weekly timer without an invented weekday or cut-off. P07/P08 initiation timing remains unspecified.

## Coverage and principal relationships

Process and requirement IDs refer to the [agreed business analysis](business-analysis.md). P03 and P04 retain their separate business coverage within one displayed activity.

| Process | Strategic responsibility and outcome | Requirements |
| --- | --- | --- |
| P01 | Manage catalogue and availability, including seasonal information and conditional certification checks. | ER2, ER3, ER5, ER9, ER13 |
| P02 | Support product discovery, searching and selection using catalogue information. | ER4, ER5 |
| P03-P04 | Coordinate supplier-specific orders and fulfilment arrangements, obtain payment outcomes, calculate producer allocations and 5% commission, and retain purchase links. | ER3, ER6, ER7, ER9, ER14 |
| P05 | Settle producer payments weekly and retain accounting and tax-reporting audit trails. | ER7, ER8, ER14 |
| P06 | Investigate reports, contain confirmed issues where appropriate, trace affected customers, communicate and obtain authorised resolution. | FR1-FR14, supporting ER9 |
| P07 | Calculate postcode-based food miles. | ER10 |
| P08 | Promote surplus announcements and last-minute discounts. | ER11 |
| P09 | Share producer recipes, storage guidance and farm stories with the community. | ER12 |

The principal relationships remain meaningful without forcing a single sequence:

- Catalogue information from P01 supports discovery and orders. A customer selection may lead to checkout, but discovery does not require a purchase.
- Successful payment inside P03-P04 precedes order confirmation, stock changes and producer notification. Order confirmation does not mean delivery has completed. Declines, service failures and retry handling remain encapsulated; no failed payment is treated as successful.
- Order/payment allocations support P05's weekly settlement. Checkout and settlement remain separate because their timing and outcomes differ.
- Purchase links support P06's customer traceability; appropriate incident sale restrictions affect catalogue availability. These dependencies remain documented even though the cylinders and data arrows were removed.
- P08 sends **Surplus offers** and P09 sends **Community content** directly to Customers. Producer content enters P09. P07-P09 support sustainability, waste reduction and community education without becoming mandatory purchase steps.

ER1 defines the 20-mile Bristol city-centre context, not an automatic outside-area rejection rule. The minimum 48-hour producer preparation lead time constrains order arrangements, rather than requiring a process delay. ER13's producer usability and ER14's financial compliance apply across the relevant activities. Secure financial processing, audit records and customer-product-producer traceability remain requirements despite their simplified representation.

## P06 responsibilities and open decisions

Only P06 is selected for detailed implementation. The [functional scope](functional-scope.md) defines the following responsibilities inside the collapsed activity:

- **A: investigation and appropriate product containment (FR1-FR8), led by Isam.** Accept customer, producer or administrator reports; record the incident; identify product, producer and orders; obtain producer evidence; assess risk and possible customer impact; support no-risk closure subject to agreed authority; temporarily suspend further sale for a confirmed issue where appropriate.
- **B: customer communication and authorised resolution (FR9-FR14), led by Hakim.** Identify affected recipients, send appropriate notices, record each outcome including failures, support alternative/manual follow-up and coordinate authorised review after required actions. The authorised representative decides closure or further action.

A passes to B when customers could be affected; confirmed risk is not a prerequisite. Further investigation returns to A; communication remains in B. If both are requested, investigate first and return to B for outstanding communication and review. Preserve the same incident history and completed notification results; returns do not automatically resend notices. Missing evidence or failed lookups are not no-risk findings. A later no-risk finding does not bypass outstanding work or required review. These routes are encapsulated, not explicitly drawn on the strategic canvas.

Staff assignments and permissions, suspension criteria, early no-risk closure/review authority, affected-order status filters, response deadlines, failed-contact policies, reinstatement and technical handover remain unresolved. Proposed seeded data and notification simulations are not new approvals. P07's inputs, recipient and timing; P08's authorship, approval and relationship to preparation lead time; and P09's moderation responsibility also remain unspecified. No additional notification, logistics, mapping or payout provider is assumed.

## Layout and verification

The final layout gives the payment service its own space between the marketplace and Customers. Checkout passes above it, payment request/result connect directly to it, and purchase result passes below. Customer reports, notices, surplus offers and community content have separate aligned routes. Message labels sit beside their arrows; the producer-content label is beside its route into P09. Activities use consistent sizes and spacing, and pool/lane headings remain readable.

The replacement is byte-for-byte identical to the previously rendered and checked standalone layout. Checks on that artifact included official BPMN XML/DI schemas, unique IDs and references, lane membership, valid independent paths, correct sequence/message boundaries, eight collapsed subprocess markers and weekly cadence. bpmn-js imported it without warnings and produced a schema-valid roundtrip. Its PNG and vector PDF were visually inspected; rendered text bounds were checked for collisions. Camunda Desktop itself was not launched.

After replacement, the repository file was checked against the standalone source, including schema validation, references, process coverage and documentation consistency. The strategic model supports the brief's major processes, responsibilities, participants, services and relationships; technical validity alone does not establish a grade or tutor acceptance. No SD/SR model files were available locally for direct cross-model verification.

## Sprint 1 review history

The 25 October scope cross-check compared the scope at [9b072a6](https://github.com/OmarFrouh/DaESD-Group-40/commit/9b072a629d89225d161107d0fc11894864fd8eff) with the preceding model at [066473b](https://github.com/OmarFrouh/DaESD-Group-40/commit/066473bc9468982068a0deb0d663b3437525d939). Riyad approved the coordination correction in [PR #22](https://github.com/OmarFrouh/DaESD-Group-40/pull/22), where Isam recorded [his confirmation](https://github.com/OmarFrouh/DaESD-Group-40/pull/22#issuecomment-6400993565). Riyad also approved the wording corrections in [PR #23](https://github.com/OmarFrouh/DaESD-Group-40/pull/23).

Hakim approved rationale/A in [PR #24](https://github.com/OmarFrouh/DaESD-Group-40/pull/24); Isam approved B in [PR #25](https://github.com/OmarFrouh/DaESD-Group-40/pull/25). Both are merged. Riyad's [combined check](https://github.com/OmarFrouh/DaESD-Group-40/issues/11#issuecomment-6401984028) at `e2fe253` found no substantive coverage or routing mismatch. He recorded a four-person walkthrough on 25 October with no additional issues and approved the reconciled records at `52b9d53` in [PR #28](https://github.com/OmarFrouh/DaESD-Group-40/pull/28), now merged. Later approval-record changes in #26/#27 are preserved and were outside that reviewed commit.

These completed checks concern the preceding model and records. They are historical evidence, not approval of the simplified 2 November revision. The current documentation preserves the agreed A/B scope without marking a new group walkthrough or tutor confirmation complete.

## Sources and attribution

- *Case Study - v2*, Bristol Regional Food Network - Digital Marketplace, pp1-2.
- *Task 1 - Use Cases*, pp1-3; selected UC3 on p3.
- Current supplied *UFCFTR-30-3 Task 1 assessment brief* (`UFCFTR-30-3_Task_1_.pdf`), PDF p3 (strategic model requirements) and PDF p12 / printed p14 (Sprint 1 rubric).
- Repository [business analysis](business-analysis.md), [functional scope](functional-scope.md) and [decision notes](meeting-notes.md).
- [OMG BPMN 2.0.2 specification and schemas](https://www.omg.org/spec/BPMN/2.0.2/), including Data Stores (printed p207).

Generative AI assisted simplification, XML editing, layout and checking, following the group's stated tutor permission. The group remains responsible for understanding, explaining and accurately acknowledging that assistance.
