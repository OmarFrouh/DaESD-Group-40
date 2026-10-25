# Strategic enterprise model

Group 40 | S1-03 | Developers: Omar, Riyad (Allel), Isam and Hakim | Editor and publisher: Omar

**Status:** original model prepared on 19 October; revised on 24 October 2026. Group walkthrough and peer review are pending. Dr Khoa agreed the A/B split on 19 October, reported by Omar on 24 October. Detailed policies and proposed simulations remain open; see [decision notes](meeting-notes.md).

## Development responsibilities

All four members developed the strategic BPMN together from the agreed enterprise analysis. Omar handled editing and pushed the shared model to GitHub as organiser.

| Member | Strategic BPMN contribution |
| --- | --- |
| Omar | Enterprise overview, participants and responsibilities; catalogue management and customer browsing (P01-P02). |
| Riyad (Allel) | Ordering, payments, commission and producer settlements (P03-P05). |
| Isam | Quality incidents: reporting, investigation, containment, traceability, customer communication and resolution (P06). |
| Hakim | Food miles, surplus offers, waste reduction and community content (P07-P09). |

Each member explains and maintains their section; all four check the connections across the model. Riyad coordinates the remaining peer review, with each section checked by another member. These strategic sections are separate from the detailed model responsibilities: Omar leads SD, Riyad leads SR, Isam leads operational A and Hakim leads operational B.


## Model structure

The central pool is the Bristol Regional Food Network marketplace. Its five lanes group business functions; they do not create staff departments. Customers, producers, the payment service and the certification service are separate participants. The three customer segments in the business analysis share the Customers participant.

Solid arrows show work order inside the marketplace. Dashed arrows show messages across participant boundaries. Dotted data arrows show information read or maintained. Repeated catalogue and purchase-store symbols refer to the same logical records, not separate databases. The cylinder symbols describe retained information, not a prescribed implementation architecture.

We modelled the triggered flows independently. Browsing does not require a purchase, settlement runs weekly, and quality reports can arrive independently of checkout. The two incident starts represent external reporters and an internal administrator; the exclusive merge does not wait for both.

The named tasks represent substantial business activities. Their internal forms, decisions, retries and services are described in the activity documentation and will be expanded where required. P03 appears before and after P04 to show that successful payment precedes confirmation, stock updates and producer notification. Order confirmation does not mean delivery has completed. P06 now shows proposed A and B activities, a no-risk closure route and the routes for further investigation or customer follow-up.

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

Only P06 is selected for detailed implementation. A covers investigation and product containment; B covers affected-customer communication and resolution. Their connection is shown in the diagram. The A/B split is approved; exact handoff details, permissions and simulations still need agreement.

Possible customer impact can proceed from A to B before the risk is confirmed. Missing evidence is not a no-risk finding. Suspension still requires a confirmed issue and must be appropriate. B records individual notification results, handles failed contact and obtains authorised final review after the required work.

The reviewer can close the incident, return it to A for further investigation, or return it to B for further communication or follow-up. Returning work keeps the same incident and completed notification results. A case returned for investigation must come back to B for outstanding work and review, even if the new finding is no risk; it cannot bypass review through early closure. New alerts are not sent automatically on every return.

The return categories are our proposed division of further-action work. Early no-risk closure authority and operational staff assignments remain unresolved. The gateway conditions record the intended decisions; this strategic file is not an executable workflow.

P04's continuation represents successful payment. Declined-payment retry opportunities and service failures remain within that activity until resolved; the diagram does not imply that a failed or unavailable payment confirms an order. Exact retry, cancellation and response-time policies are not prescribed here.

The environmental-information and surplus-offer conditions represent independent business triggers. Their precise timing, responsibility and inputs remain to be agreed. The environmental-report recipient and the relationship between last-minute surplus offers and preparation lead time are open questions. Our model does not assume an additional notification, logistics or mapping provider.

## Model check

The diagram covers P01-P09 and the 20-mile Bristol city-centre scope. Activities are assigned to functional lanes, sequence flows stay within the marketplace and messages connect separate participants. Each start has a route to a business outcome. The revision passed BPMN schema and import checks without warnings; group review remains pending.


## Sources

- *Case Study - v2*, Bristol Regional Food Network - Digital Marketplace, pp1-2.
- *Task 1 - Use Cases*, pp1-3; selected UC3 on p3.
- *Task 1 assessment brief*, pp3-4 and Sprint 1 marking criteria.
- [BPMN 2.0.2 specification](https://www.omg.org/spec/BPMN/2.0.2/About-BPMN) for notation.
