# Strategic enterprise model

Group 40 | S1-03 | Developers: Omar, Riyad (Allel), Isam and Hakim | Editor and publisher: Omar

**Status:** model prepared on 19 October 2026; group walkthrough and peer review pending. The two detailed UC3 functionality boundaries still need tutor agreement.

## Development responsibilities

All four members developed the strategic BPMN together from the agreed enterprise analysis. Omar handled editing and pushed the shared model to GitHub as organiser.

| Member | Strategic BPMN contribution |
| --- | --- |
| Omar | Enterprise overview, participants and responsibilities; catalogue management and customer browsing (P01-P02). |
| Riyad (Allel) | Ordering, payments, commission and producer settlements (P03-P05). |
| Isam | Quality incidents: reporting, investigation, containment, traceability, customer communication and resolution (P06). |
| Hakim | Food miles, surplus offers, waste reduction and community content (P07-P09). |

Each member explains and maintains their section; all four check the connections across the model. Riyad coordinates the remaining peer review, with each section checked by another member. These strategic sections are separate from the detailed model responsibilities: Omar leads SD, Riyad leads SR, Isam leads operational A and Hakim leads operational B.

## Open the model

- [Editable BPMN](../models/strategic.bpmn): download the file and import it into the group's Camunda Web Modeler project, or open it in a BPMN desktop modeler.

The BPMN file contains the editable model and its saved diagram layout. This strategic model describes the enterprise and is non-executable. Operational A and B will contain the executable UC3 detail.

## How to read it

The central pool is the Bristol Regional Food Network marketplace. Its five lanes group business functions; they do not create staff departments. Customers, producers, the payment service and the certification service are separate participants. The three customer segments in the business analysis share the Customers participant.

Solid arrows show work order inside the marketplace. Dashed arrows show messages across participant boundaries. Dotted data arrows show information read or maintained. Repeated catalogue and purchase-store symbols refer to the same logical records, not separate databases. The cylinder symbols describe retained information, not a prescribed implementation architecture.

Read each triggered flow independently. Browsing does not require a purchase, settlement runs weekly, and quality reports can arrive independently of checkout. The two incident starts represent external reporters and an internal administrator; the exclusive merge does not wait for both.

The named tasks represent substantial business activities. Their internal forms, decisions, retries and services are described in the activity documentation and will be expanded where required. P03 appears before and after P04 to show that successful payment precedes confirmation, stock updates and producer notification. Order confirmation does not mean delivery has completed.

## Coverage

Process and requirement IDs refer to the [agreed business analysis](business-analysis.md).

| Process | Strategic responsibility and outcome | Requirements |
| --- | --- | --- |
| P01 | Validate and maintain the catalogue, including seasonal availability and conditional certification checks. | ER2, ER3, ER5, ER9, ER13 |
| P02 | Help customers discover products and assemble selections from catalogue information. | ER4, ER5 |
| P03 | Check availability and agree supplier-specific orders and fulfilment arrangements; confirm orders after successful payment and retain purchase links. | ER3, ER6, ER9 |
| P04 | Process payment, support retry/exception handling, and calculate producer amounts and 5% commission. | ER7, ER14 |
| P05 | Settle producer amounts weekly and maintain accounting and tax-reporting audit records. | ER7, ER8, ER14 |
| P06 | Investigate quality reports, contain confirmed issues where appropriate, trace affected customers, record communication results and resolve incidents through the required review. | FR1-FR14, ER9 |
| P07 | Produce postcode-based food-mile information. | ER10 |
| P08 | Communicate surplus announcements and last-minute discounts. | ER11 |
| P09 | Enable producer recipes, storage guidance and farm stories to reach the community. | ER12 |

ER1 establishes the 20-mile Bristol business context. ER13 applies to producer-facing usability; ER14 applies to financial processing. These constraints do not create extra workflow steps. The minimum 48-hour preparation lead time constrains order arrangements; it is not a process delay. The weekly timer represents cadence, without inventing a settlement weekday or cut-off.

## Boundaries and open decisions

Only P06 is selected for detailed implementation. A covers investigation and product containment; B covers affected-customer communication and resolution. Their handoff and tutor approval remain pending.

P06 includes the no-genuine-risk outcome, appropriate suspension, individual notification results, failed-contact follow-up and authorised final review with further-action requests. The strategic model leaves early no-risk closure authority and investigation/suspension/follow-up staff assignments unresolved, as recorded in the analysis. An unresolved incident cannot reach the resolved end state.

P04's continuation represents successful payment. Declined-payment retry opportunities and service failures remain within that activity until resolved; the diagram does not imply that a failed or unavailable payment confirms an order. Exact retry, cancellation and response-time policies are not prescribed here.

The environmental-information and surplus-offer conditions are modelling choices for independent business triggers. Their precise timing, responsibility and inputs remain to be agreed. The case does not prescribe an environmental-report recipient. Also clarify how last-minute surplus offers fit the preparation lead time. No additional notification, logistics or mapping provider is assumed.

## Model check

The diagram covers P01-P09 and the agreed enterprise boundaries. Activities are assigned to functional lanes, sequence flows stay within the marketplace and messages connect separate participants. Each start leads to a business outcome.

The file opens with its saved layout, which has been checked for legibility. Group walkthrough, peer review and tutor agreement remain pending.

## Sources

- *Case Study - v2*, Bristol Regional Food Network - Digital Marketplace, pp1-2.
- *Task 1 - Use Cases*, pp1-3; selected UC3 on p3.
- *Task 1 assessment brief*, pp3-4 and Sprint 1 marking criteria.
- [BPMN 2.0.2 specification](https://www.omg.org/spec/BPMN/2.0.2/About-BPMN) for notation.
