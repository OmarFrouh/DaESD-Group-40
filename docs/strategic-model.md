# Strategic enterprise model

Current follow-up, 2 November 2026: Sprint 1 is complete. Strategic simplification and unresolved implementation decisions are tracked in [S2-01](https://omarfrouh.atlassian.net/browse/DESD40-19). Existing broad A/B approval is unchanged.

Group 40 | S1-03 | Developers: Omar, Riyad (Allel), Isam and Hakim | Editor and publisher: Omar

**Status:** model revised on 24 October; approval wording corrected on 25 October. Riyad approved #23 and completed the [combined check](https://github.com/OmarFrouh/DaESD-Group-40/issues/11#issuecomment-6401984028) at `e2fe253`, finding no substantive coverage or routing mismatch. Riyad recorded no additional walkthrough issues and approved the records in [PR #28](https://github.com/OmarFrouh/DaESD-Group-40/pull/28). Dr Khoa’s broad A/B approval is recorded; simulations and detailed policies remain open.

## Development responsibilities

All four members developed the strategic BPMN together from the agreed enterprise analysis. Omar handled editing and pushed the shared model to GitHub as organiser.

| Member | Strategic BPMN contribution |
| --- | --- |
| Omar | Enterprise overview, participants and responsibilities; catalogue management and customer browsing (P01-P02). |
| Riyad (Allel) | Ordering, payments, commission and producer settlements (P03-P05). |
| Isam | Quality incidents: reporting, investigation, containment, traceability, customer communication and resolution (P06). |
| Hakim | Food miles, surplus offers, waste reduction and community content (P07-P09). |

Each member explains and maintains their section; all four check the connections across the model. Riyad completed the combined review and approved the reconciled records in PR #28. These strategic sections are separate from the detailed model responsibilities: Omar leads SD, Riyad leads SR, Isam leads operational A and Hakim leads operational B.


## Model structure

The central pool is the Bristol Regional Food Network marketplace. Its five lanes group business functions; they do not create staff departments. Customers, producers, the payment service and the certification service are separate participants. The three customer segments in the business analysis share the Customers participant.

Solid arrows show work order inside the marketplace. Dashed arrows show messages across participant boundaries. Dotted data arrows show information read or maintained. Repeated catalogue and purchase-store symbols refer to the same logical records, not separate databases. The cylinder symbols describe retained information, not a prescribed implementation architecture.

We modelled the triggered flows independently. Browsing does not require a purchase, settlement runs weekly, and quality reports can arrive independently of checkout. The two incident starts represent external reporters and an internal administrator; the exclusive merge does not wait for both.

The named tasks represent substantial business activities. Their internal forms, decisions, retries and services are described in the activity documentation and will be expanded where required. P03 appears before and after P04 to show that successful payment precedes confirmation, stock updates and producer notification. Order confirmation does not mean delivery has completed. P06 shows A and B activities, a no-risk closure route and the routes for further investigation or customer follow-up.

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

Only P06 is selected for detailed implementation. A covers investigation and product containment; B covers affected-customer communication and resolution. Their connection is shown in the diagram. Dr Khoa approved the broad A/B split. The current written scope defines sequential handover and return routes; technical handoff details, permissions and proposed simulations remain open.

Possible customer impact can proceed from A to B before the risk is confirmed. Missing evidence is not a no-risk finding. Suspension still requires a confirmed issue and must be appropriate. B records individual notification results, handles failed contact and obtains authorised final review after the required work.

The reviewer can close the incident, return it to A for further investigation, or return it to B for further communication or follow-up. Returning work keeps the same incident and completed notification results. A case returned for investigation must come back to B for outstanding work and review, even if the new finding is no risk; it cannot bypass review through early closure. New alerts are not sent automatically on every return.

The return categories match the current written scope. If both investigation and contact work are requested, A investigates first and B then completes outstanding communication and review. Early no-risk closure authority and operational staff assignments remain unresolved. The gateway conditions record the intended decisions; this strategic file is not an executable workflow.

P04's continuation represents successful payment. Declined-payment retry opportunities and service failures remain within that activity until resolved; the diagram does not imply that a failed or unavailable payment confirms an order. Exact retry, cancellation and response-time policies are not prescribed here.

The environmental-information and surplus-offer conditions represent independent business triggers. Their precise timing, responsibility and inputs remain to be agreed. The environmental-report recipient and the relationship between last-minute surplus offers and preparation lead time are open questions. Our model does not assume an additional notification, logistics or mapping provider.

## Scope check - 25 October

Checked the written scope and business analysis at [9b072a6](https://github.com/OmarFrouh/DaESD-Group-40/commit/9b072a629d89225d161107d0fc11894864fd8eff) against the strategic BPMN published in [066473b](https://github.com/OmarFrouh/DaESD-Group-40/commit/066473bc9468982068a0deb0d663b3437525d939). A covers FR1-FR8; B covers FR9-FR14; both support ER9. The handover, no-risk route and further-action routes are consistent. Approval wording needed correcting; no routing or layout changes were needed.

Riyad approved the coordination correction in [PR #22](https://github.com/OmarFrouh/DaESD-Group-40/pull/22). Isam recorded [his confirmation](https://github.com/OmarFrouh/DaESD-Group-40/pull/22#issuecomment-6400993565) there. Rationale/A [PR #24](https://github.com/OmarFrouh/DaESD-Group-40/pull/24) was approved by Hakim; B [PR #25](https://github.com/OmarFrouh/DaESD-Group-40/pull/25) was approved by Isam. Both are merged. Riyad then recorded the [combined check](https://github.com/OmarFrouh/DaESD-Group-40/issues/11#issuecomment-6401984028) at `e2fe253`. He recorded a four-person walkthrough on 25 October with no additional issues. He approved the reconciled records at `52b9d53` in [PR #28](https://github.com/OmarFrouh/DaESD-Group-40/pull/28), now merged. The later approval-record changes in #26/#27 are preserved and were outside that reviewed commit.

## Model check

The diagram covers P01-P09 and the 20-mile Bristol city-centre scope. Activities are assigned to functional lanes, sequence flows stay within the marketplace and messages connect separate participants. Each start has a route to a business outcome. The current file passes BPMN schema and import checks without warnings. Riyad approved the wording corrections in [PR #23](https://github.com/OmarFrouh/DaESD-Group-40/pull/23). The [combined check](https://github.com/OmarFrouh/DaESD-Group-40/issues/11#issuecomment-6401984028) is recorded. The walkthrough found no additional issues; Riyad approved the records in [PR #28](https://github.com/OmarFrouh/DaESD-Group-40/pull/28).


## Sources

- *Case Study - v2*, Bristol Regional Food Network - Digital Marketplace, pp1-2.
- *Task 1 - Use Cases*, pp1-3; selected UC3 on p3.
- *Task 1 assessment brief*, pp3-4 and Sprint 1 marking criteria.
- [BPMN 2.0.2 specification](https://www.omg.org/spec/BPMN/2.0.2/About-BPMN) for notation.
