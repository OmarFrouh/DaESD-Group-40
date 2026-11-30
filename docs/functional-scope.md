# UC3 Functional Scope

Current follow-up, 2 November 2026: Sprint 1 is complete. Strategic simplification and unresolved implementation decisions are tracked in [S2-01](https://omarfrouh.atlassian.net/browse/DESD40-19). Existing broad A/B approval is unchanged.

## Rationale

We selected UC3 because it addresses food-quality or safety concerns about products already sold through the marketplace. Records linking customers, products, producers and purchases support investigation and contact with affected customers. A investigates the concern and handles appropriate product containment; B manages customer communication, notification outcomes and authorised incident resolution. Each functionality involves information handling, interaction with people, business decisions and alternative outcomes. This keeps detailed implementation focused on UC3 within the wider strategic marketplace model.

Dr Khoa approved the broad A/B split on 19 October, as reported by Omar on 24 October in the [decision notes](meeting-notes.md#19-october-2026-tutor-agreement). The group has agreed sequential coordination with return routes, confirmed by Isam on [PR #22](https://github.com/OmarFrouh/DaESD-Group-40/pull/22#issuecomment-6400993565); A’s section 6 records the rule. The local A/B workflow is running in Camunda. Open operating rules and demo decisions are listed below.

## Functionality A: Incident investigation and appropriate product containment

**Scope author:** Isam

**Status:** Broad A/B split approved by Dr Khoa; sequential coordination and return routes agreed by the group on [PR #22](https://github.com/OmarFrouh/DaESD-Group-40/pull/22#issuecomment-6400993565). Hakim reviewed and approved this A revision on 25 October 2026 in [PR #24](https://github.com/OmarFrouh/DaESD-Group-40/pull/24#pullrequestreview-5644490431).

### 1. Purpose and outcomes

A investigates concerns about food sold through the marketplace and handles appropriate action to prevent further sales. It produces an incident record containing the evidence, findings, product sale status and next step.

### 2. Trigger

A customer, producer or marketplace administrator reports a potential food-quality or safety issue, such as an undeclared allergen, incorrect best-before date or contamination.

### 3. Participants and responsibilities

| Participant | Responsibility |
| --- | --- |
| Reporter | Provides the concern and available details. |
| Responsible producer | Supplies further information about the product and issue. |
| Marketplace system | Records the incident and retrieves linked product, producer and order information. |
| Person responsible for investigation and containment | Assesses evidence, records findings and carries out authorised containment actions. Staff roles and permissions are still open. |

### 4. Main work

1. **Record the report:** create an incident reference and save the reported concern.
2. **Identify the product and producer:** establish which product is involved and who supplied it.
3. **Find linked orders:** retrieve customer orders containing that product, excluding unrelated records.
4. **Contact the producer:** request further information and save the request and response as evidence.
5. **Assess the evidence:** record the findings, reasoning, possible customer impact and work still needed.
6. **Record the outcome and action:** record a no-risk finding and apply the closure authority and review policy once agreed. If the issue is confirmed, temporarily suspend further sale where appropriate and record the decision and sale status. Follow section 6 for handover and return routes, and section 7 when information is incomplete.

### 5. Information needed and produced

A uses the report and reporter details, product information, producer contact details, linked orders and available evidence.

It maintains the incident reference, information requests and responses, assessment and reasoning, any suspension decision, current sale status, remaining work and whether the incident still needs final review by B. These are business information needs, not a database design.

### 6. Scope boundaries and handover to B

**A owns** investigation, producer evidence gathering and appropriate product containment. **B owns** affected-recipient identification, customer communication, notification outcomes, failed-contact follow-up and coordination of authorised final review.

**Agreed coordination:** use a sequential A → B flow with return routes, as [confirmed on PR #22](https://github.com/OmarFrouh/DaESD-Group-40/pull/22#issuecomment-6400993565). A passes the incident to B when customers could be affected; confirmation is not required. Further investigation returns to A; further communication stays in B. If both are requested, retain both actions, complete the investigation first, then return findings to B for outstanding communication and review. Findings return to B whenever outstanding work or final review remains, including after a no-risk finding. Preserve the same incident history and completed notification results throughout; returning to B does not automatically resend notifications. Closure requires completion of required actions and any required authorised review; the agreed early no-risk authority and the current demo default are recorded in [Sprint 3 policy decisions](#sprint-3-policy-decisions-and-implementation-status).

**What A supplies:** the incident reference, product and producer details, relevant order links, findings and evidence, uncertainties, sale status and outstanding actions. The [handover notes](operational-traceability.md#handover) describe the fields used in Camunda.

Checkout, payment processing and the full product-listing process are outside this selected implementation.

### 7. Alternatives and unresolved cases

- **Product cannot be identified:** keep the report and obtain clarification.
- **A lookup fails:** record the failure and keep the required lookup work open. A failed lookup is different from a successful search with no matches.
- **Producer does not reply or evidence is insufficient:** retain available evidence and requests, record what is missing and keep the necessary investigation open.

These information gaps are not evidence of “no risk”. Any further action follows the policy agreed by the group and module team.

### 8. Acceptance checklist

These are our acceptance checks. The [Camunda test record](operational-traceability.md#local-camunda-checks-15-november-2026) shows which cases ran locally.

- [ ] Each permitted reporter can create an incident linked to the correct product.
- [ ] The correct producer and relevant orders are found, and producer requests and responses are retained.
- [ ] Findings and reasoning are saved; no-risk closure follows the agreed authority.
- [ ] Handover follows section 6, including possible customer impact before confirmation and visible outstanding actions.
- [ ] Where suspension is appropriate for a confirmed issue, further sale is stopped and the decision and sale status are recorded.
- [ ] Missing product details, failed lookups and missing evidence remain visible and do not produce an automatic safe outcome.
- [ ] Further-action cases follow section 6, including investigation before communication when both are requested.

### 9. Sources, verification and open decisions

**Requirements trail:** the [UC3 functional requirements](business-analysis.md#uc3-functional-requirements), [enterprise requirements](business-analysis.md#enterprise-requirements) and [UC3 business rules](business-analysis.md#uc3-business-rules) provide the repository requirements baseline. A covers FR1-FR8 and supports ER9’s traceability requirement; it does not implement ER9’s full product-information scope.

| Requirement | Coverage in A |
| --- | --- |
| FR1 | Accept a report from a customer, producer or marketplace administrator (sections 2-4). |
| FR2 | Create and retain the incident record (sections 4-5). |
| FR3 | Identify the affected product (section 4). |
| FR4 | Retrieve the responsible producer’s information (section 4). |
| FR5 | Find orders containing the affected product (sections 4-5). |
| FR6 | Contact the producer and retain requests and evidence (sections 4-5). |
| FR7 | Record the risk assessment and support no-risk closure or escalation when customers could be affected, subject to the unresolved early-closure authority (sections 4 and 6). |
| FR8 | Temporarily suspend further sale for a confirmed issue where appropriate (section 4). |
| ER9 (supporting) | Retain product, producer and order links for customer traceability and handover (sections 5-6). |

**Module sources:** the [business analysis source key](business-analysis.md#sources) identifies **U**, *Task 1 - Use Cases*, page 3 (UC3 reporting, investigation, traceability, suspension, communication and review), and **C**, *Case Study - v2*, page 2 (product information and customer-product-producer traceability). These are supplied module materials, not files stored in this repository. U p3 underpins FR1-FR8; C p2 underpins ER9.

**Decision evidence:** the [tutor decision](meeting-notes.md#19-october-2026-tutor-agreement) records approval of the broad split. [Isam’s agreement on PR #22](https://github.com/OmarFrouh/DaESD-Group-40/pull/22#issuecomment-6400993565) confirms the group’s coordination and return routes; it does not resolve detailed implementation policies.

**Review:** Hakim approved [PR #24](https://github.com/OmarFrouh/DaESD-Group-40/pull/24), with the approval record preserved in [PR #26](https://github.com/OmarFrouh/DaESD-Group-40/pull/26). Riyad’s [combined check](https://github.com/OmarFrouh/DaESD-Group-40/issues/11#issuecomment-6401984028) at `e2fe253` found no substantive coverage or routing mismatch. Riyad recorded no additional walkthrough issues and approved the reconciled records in [PR #28](https://github.com/OmarFrouh/DaESD-Group-40/pull/28).

#### Functionality A: Current implementation and remaining detail

- **Investigation and suspension.** We propose that marketplace staff investigate and an authorised representative approves suspension when continued sale could put customers at risk. We still need to agree staff permissions and the criteria for suspension and reinstatement.
- **Early closure.** The team agreed to authorised review in A when the evidence supports no risk and all required work is complete. The current demo default still keeps the case open.
- **Order eligibility.** The local run uses fulfilled orders. The [agreed rule](#sprint-3-policy-decisions-and-implementation-status) also considers whether later cancelled or refunded orders reached the customer.
- **Missing information.** Keep available evidence. The investigator records an owner and deadline for producer follow-up. The team agreed that possible customer impact can justify escalation while evidence work remains open. Specific deadline durations still need definition.
- **Demo data.** Dr Khoa approved the A/B split. The team agreed to use fictional orders and simulated notifications, subject to tutor confirmation for assessment.

## Functionality B: Customer communication and authorised resolution

**Scope author:** Hakim

**Status:** Broad A/B split approved by Dr Khoa; sequential coordination and return routes agreed by the group on [PR #22](https://github.com/OmarFrouh/DaESD-Group-40/pull/22#issuecomment-6400993565). Isam reviewed and approved this B revision on 25 October 2026 in [PR #25](https://github.com/OmarFrouh/DaESD-Group-40/pull/25#pullrequestreview-5644595663).

### 1. Purpose and outcomes

B identifies customers who could be affected by a reported food-quality or safety issue, arranges appropriate communication and records the result for each recipient. It makes failed contact and further work visible, then supports an authorised decision about closure or further action.

It produces customer and order links, notification and follow-up records, and the authorised review decision within the existing incident history.

### 2. Trigger

B starts when A identifies that customers could be affected. The issue does not have to be confirmed before B can begin; communication must reflect what is actually known.

B also resumes when further investigation returns findings and the incident still has outstanding work or requires final review. Returning to B does not automatically mean sending every notification again.

### 3. Participants and responsibilities

| Participant | Responsibility |
| --- | --- |
| A's investigation and containment work | Supplies findings, relevant order links, sale status and outstanding actions; provides updates after further investigation. |
| Affected customer | Receives appropriate information about the concern. Receipt or reading must not be assumed without evidence. |
| Marketplace system | Retrieves customer and order links, supports notification attempts and records individual results and incident history. |
| Person responsible for communication and follow-up | Arranges appropriate communication and records alternative contact or manual follow-up. The exact role and permissions remain open. |
| Authorised marketplace representative | Reviews the incident after required actions are complete and decides whether to close it or request further action. |

B uses a local notification simulator. It records each send outcome and any follow-up separately. The group agreed to use the simulator for the demo. Tutor confirmation for the assessment is pending.

### 4. Main work

1. **Receive the incident from A:** retrieve the existing reference, concern, product and producer details, relevant order links, findings, uncertainties, sale status and outstanding actions.
2. **Identify affected customers:** use the relevant purchase links to establish which customers could be affected. Preserve links to their affected orders and exclude unrelated purchases.
3. **Prepare appropriate communication:** determine the recipients and information to communicate, distinguishing suspected concerns from confirmed findings. Channels and any message-approval responsibilities need agreement.
4. **Send notifications and record each result:** retain the outcome for each recipient. Record only what the supporting mechanism establishes; acceptance by a service does not prove delivery or reading.
5. **Handle failed contact:** identify recipients needing alternative communication or manual follow-up. Record the work and its outcome without discarding successful results or automatically repeating all notifications.
6. **Prepare the review evidence:** bring together investigation updates, containment status, notification outcomes and completed or outstanding actions. Required investigation, containment and communication work must be accounted for before closure.
7. **Obtain authorised review:** once required actions are complete, the authorised marketplace representative reviews the evidence and either closes the incident or requests further action. Unresolved contact must remain visible; its treatment requires an agreed policy.
8. **Record and route the decision:** retain the decision, reasoning and outstanding actions. Follow section 6 for further-action routes and preservation of the incident history and completed notification results.

### 5. Information needed and produced

B uses the existing incident reference, reported concern, product and producer details, relevant orders, customer contact information, findings, uncertainties, any product restriction and remaining work from A.

It maintains affected customer and order links, notification attempts and individual outcomes, evidence of alternative contact or manual follow-up, outstanding actions, review decisions and incident status and history.

These are business information needs, not an agreed database schema or API contract.

### 6. Scope boundaries and handover with A

**B owns** affected-recipient identification, customer communication, notification results, failed-contact follow-up and coordination of authorised final review. The authorised representative makes the closure or further-action decision.

**A owns** investigation, producer evidence gathering and appropriate product containment. A finds the relevant orders. B uses those links to identify the recipients.

**Agreed coordination and return routes:** follow [A’s section 6](#6-scope-boundaries-and-handover-to-b), as [confirmed on PR #22](https://github.com/OmarFrouh/DaESD-Group-40/pull/22#issuecomment-6400993565). It records the handover before confirmation, investigation-first order when both types of work are requested, return to B for outstanding work or final review, and preservation of the incident history and completed notification results.

Checkout, payment processing, the full product-listing process and automatic product reinstatement are outside B. The agreed early no-risk review can occur in A before escalation when the required work is complete. The current demo keeps that route pending.

### 7. Alternatives and unresolved cases

- **One customer has several affected orders:** retain all relevant order links. Agree how to avoid accidental duplicate messages without hiding the affected purchases.
- **Some notifications succeed and others fail:** preserve individual results and identify failed recipients for follow-up.
- **Contact details are unusable or a service is unavailable:** record the problem and outstanding work. Do not mark contact as successful.
- **Traceability lookup fails:** retain the failure as unresolved work. A technical failure is different from a successful lookup with no matches.
- **A valid lookup finds no affected customers:** retain the result and evidence, then follow the agreed review route. No recipients does not prove the underlying concern was false.
- **A customer remains unreachable:** record the alternative or manual attempt and leave unresolved required follow-up visible to the reviewer. The timing and further escalation details still need definition.
- **The incident returns after further work:** use its existing history and results to determine what remains; do not automatically resend every alert.

### 8. Acceptance checklist

These are our acceptance checks. The [Camunda test record](operational-traceability.md#local-camunda-checks-15-november-2026) shows which cases ran locally.

- [ ] B can receive an incident before confirmation when customers could be affected, with communication appropriate to the known concern.
- [ ] The correct affected customers and order links are identified, excluding unrelated purchases.
- [ ] Each recipient's notification outcome is retained separately, without claiming delivery or reading beyond the available evidence.
- [ ] Failed contact is visible for alternative communication or manual follow-up, and successful results are preserved.
- [ ] Failed lookups, unusable contact details and service failures remain visible and do not create an automatic successful outcome.
- [ ] A valid result with no affected customers retains its evidence and follows the agreed review route.
- [ ] Closure requires completed required actions and an authorised review decision; unresolved work is not silently treated as complete.
- [ ] Further-action cases follow section 6, including investigation before communication when both are requested and preservation of completed results.

### 9. Sources, verification and open decisions

**Requirements trail:** the [UC3 functional requirements](business-analysis.md#uc3-functional-requirements), [enterprise requirements](business-analysis.md#enterprise-requirements) and [UC3 business rules](business-analysis.md#uc3-business-rules) provide the repository requirements baseline. B covers FR9-FR14 and supports ER9’s traceability requirement; it does not implement ER9’s full product-information scope.

| Requirement | Coverage in B |
| --- | --- |
| FR9 | Identify affected customers from A’s relevant order links, excluding unrelated purchases (sections 4-5). |
| FR10 | Prepare and send appropriate notifications reflecting the known concern (sections 3-4). |
| FR11 | Retain each recipient’s notification attempts and outcomes, including failures (sections 4-5). |
| FR12 | Identify failed contact and support alternative communication or manual follow-up (sections 4 and 7). |
| FR13 | Present the incident for authorised review after required actions are completed (sections 3-4). |
| FR14 | Record the authorised representative’s closure or further-action decision and follow the agreed return routes (sections 4-6). |
| ER9 (supporting) | Retain affected-customer and order links using A’s product and producer information for targeted communication (sections 4-6). |

**Module sources:** the [business analysis source key](business-analysis.md#sources) identifies **U**, *Task 1 - Use Cases*, page 3 (affected-customer identification, appropriate notification, individual outcomes, failed-contact follow-up and authorised review), and **C**, *Case Study - v2*, page 2 (product information and customer-product-producer traceability). These are supplied module materials, not files stored in this repository. U p3 underpins FR9-FR14; C p2 underpins ER9.

**Decision evidence:** the [tutor decision](meeting-notes.md#19-october-2026-tutor-agreement) records approval of the broad split. [Isam’s agreement on PR #22](https://github.com/OmarFrouh/DaESD-Group-40/pull/22#issuecomment-6400993565) confirms the group’s coordination and return routes; it does not resolve detailed implementation policies.

**Review:** Isam approved [PR #25](https://github.com/OmarFrouh/DaESD-Group-40/pull/25), with the approval record preserved in [PR #27](https://github.com/OmarFrouh/DaESD-Group-40/pull/27). Riyad’s [combined check](https://github.com/OmarFrouh/DaESD-Group-40/issues/11#issuecomment-6401984028) at `e2fe253` found no substantive coverage or routing mismatch. Riyad recorded no additional walkthrough issues and approved the reconciled records in [PR #28](https://github.com/OmarFrouh/DaESD-Group-40/pull/28).

#### Functionality B: Current implementation and remaining detail

- **Staff roles.** We propose that marketplace staff prepare messages and follow up failed contact, with an authorised representative approving messages and reviewing closure. We still need to agree the permissions and whether the same person can perform both reviews.
- **Who receives a notice.** The local demo groups fulfilled orders by customer. The team’s wider order-eligibility rule is recorded below.
- **Channels and outcomes.** The demo simulates email. B records the outcome for each recipient and retains earlier results. We still need to agree follow-up channels, deadlines and what evidence is enough to finish an unreachable-customer case.
- **Closure.** The authorised representative checks findings, containment and outstanding work. The demo requires a saved suspension for confirmed cases. The team agreed a recorded alternative when suspension is unnecessary.
- **Demo data.** The group agreed to use fictional orders and simulated notifications, subject to tutor confirmation for assessment.

## Sprint 3 policy decisions and implementation status

The group agreed these rules on 22 November. The [policy ticket](https://omarfrouh.atlassian.net/browse/DESD40-59) records the decision and the implementation tickets.

| Decision | Agreed rule | Current demo |
| --- | --- | --- |
| Early no-risk closure | An authorised reviewer may close in A when evidence supports no risk and all required work is complete. A case already escalated to B needs B review. | The default keeps early no-risk closure pending. |
| Confirmed issue without suspension | An authorised person records the exact listing, why suspension is unnecessary and its actual sale status. B checks that decision before closure. | Confirmed-case closure currently requires saved suspension. |
| Affected-order eligibility | Include delivered or collected orders even if later refunded or cancelled. Exclude orders that clearly never reached the customer and review ambiguous cases manually. | The seeded run uses fulfilled orders. |
| Missing evidence and failed contact | A records a follow-up owner and deadline and may escalate with evidence work open. B records alternative or manual contact and keeps unresolved required follow-up open. Simulated acceptance and evidence of successful contact are recorded separately. | The joint tests cover escalation, failed contact and closure blocked by unresolved work. The producer follow-up owner and deadline still need implementation. |
| Assessed demonstration | Use clearly labelled fictional orders and simulated notifications. | The launcher uses those fixtures. Tutor confirmation for the assessed demo is pending. |
