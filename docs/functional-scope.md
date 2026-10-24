# UC3 Functional Scope

## Rationale

We selected UC3 because it addresses food-quality or safety concerns about products already sold through the marketplace. Records linking customers, products, producers and purchases allow the marketplace to investigate a reported issue and contact the relevant customers. We propose dividing UC3 into two substantial functionalities: A investigates the concern and handles appropriate product containment, while B manages customer communication, notification outcomes and authorised incident resolution. Each functionality involves information handling, interaction with people, business decisions and alternative outcomes. This keeps the detailed implementation manageable by focusing on UC3, while the strategic BPMN represents the wider marketplace. The proposed division remains subject to agreement with the module team.

## Functionality A: Incident investigation and appropriate product containment

## Functionality A: incident investigation and appropriate product containment

**Owner:** Isam  
**Status:** Proposed Sprint 1 scope for group and module-team review. This describes the business work; detailed BPMN and Camunda implementation come later.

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
| Person responsible for investigation and containment | Assesses evidence, records findings and carries out authorised containment actions. The role and permissions are covered by the open questions below. |

### 4. Main work

1. **Record the report:** create an incident reference and save the reported concern.
2. **Identify the product and producer:** establish which product is involved and who supplied it.
3. **Find linked orders:** retrieve customer orders containing that product, excluding unrelated records.
4. **Contact the producer:** request further information and save the request and response as evidence.
5. **Assess the evidence:** record the findings, reasoning, possible customer impact and work still needed.
6. **Record the outcome and action:** if no genuine risk is found, follow the agreed closure policy. If the issue is confirmed, temporarily suspend further sale where appropriate and record the decision and sale status. Use section 6 for the connection to B and section 7 when information is incomplete.

### 5. Information needed and produced

A uses the report and reporter details, product information, producer contact details, linked orders and available evidence.

It maintains the incident reference, information requests and responses, assessment and reasoning, any suspension decision, current sale status, remaining work and whether the incident still needs final review by B. These are business information needs, not a database design.

### 6. Scope boundaries and handover to B

**A owns** the investigation and appropriate product containment described above. **B owns** identifying affected notification recipients, sending customer notifications, recording each result and following up failed contact. An authorised marketplace representative performs B's final review and closes the incident or requests further action.

**When B starts:** customers could be affected before the issue is confirmed. A passes the incident to B when customer impact is possible; communication must not depend on confirmation.

**What A supplies:** the incident reference, product and producer details, relevant order links, findings and evidence, uncertainties, sale status and remaining work.

**Proposed coordination to agree with Hakim:** starting B does not mean A's work is finished. A continues any necessary investigation or containment while B handles communication, sharing updates through the same incident record. The group needs to agree how these activities stay coordinated.

**Return route:** if B requests more investigation, A updates the same incident, keeps its history and completed notification results, and sends the findings back to B. If the incident still needs final review by B, it returns even when the new investigation finds no genuine risk. Requests for more customer contact stay in B.

Checkout, payment processing and the full product-listing process are outside this selected implementation.

### 7. Alternatives and unresolved cases

- **Product cannot be identified:** keep the report and obtain clarification.
- **A lookup fails:** record the failure and keep the required lookup work open. A failed lookup is different from a successful search with no matches.
- **Producer does not reply or evidence is insufficient:** retain available evidence and requests, record what is missing and keep the necessary investigation open.

These information gaps are not evidence of “no risk”. Any further action follows the policy agreed by the group and module team.

### 8. Acceptance checklist

These are proposed checks for later implementation, not completed tests.

- [ ] Each permitted reporter can create an incident linked to the correct product.
- [ ] The correct producer and relevant orders are found, and producer requests and responses are retained.
- [ ] Findings and reasoning are saved; no-risk closure follows the agreed authority.
- [ ] Possible customer impact can start B before confirmation, with A's remaining work visible.
- [ ] Where suspension is appropriate for a confirmed issue, further sale is stopped and the decision and sale status are recorded.
- [ ] Missing product details, failed lookups and missing evidence remain visible and do not produce an automatic safe outcome.
- [ ] Further investigation preserves the same incident and completed results, then returns findings for any final review still needed.

### 9. Sources, verification and open questions

**Source pages checked:**

- *Task 1 - Use Cases*, page 3: UC3 reporting, investigation, traceability, suspension, communication and review.
- *Case Study v2*, page 2: product information and records linking customers, products and producers.
- *Task 1 assessment brief*, pages 4–5: Sprint 1 scoping and module-team agreement before detailed implementation.
- *Isam Sprint 1 Guide*: proposed A/B responsibilities and return routes.

**Checks still pending:** the current `docs/business-analysis.md`, `docs/strategic-model.md` and `models/strategic.bpmn` could not be accessed. Requirement IDs and the actual P06 diagram have therefore not been verified. The source-page checks above do not establish BPMN alignment.

#### Open questions

1. Who investigates, assesses risk and authorises suspension, and when is suspension appropriate?
2. Who may close an early no-risk incident, and does that route require final review?
3. Which order statuses count for affected-order traceability?
4. What follow-up or recovery is required for missing details, failed lookups or an unanswered producer?
5. Does Hakim agree the handover, continued A work during communication, shared updates and return routes?
6. Does the module team agree the scope and any proposed seeded orders or simulated services?

No staff permissions, timeouts, retry limits, automatic closure or reinstatement rules are assumed. Record actual group agreements and tutor decisions separately from these proposals.



## Functionality B: Customer communication and authorised resolution

Hakim adds his section here.
