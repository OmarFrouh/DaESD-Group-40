# Business analysis

Group 40 | Use Case 3: Food Quality Incident and Customer Traceability

**S1-01:** Omar leads stakeholder analysis; Riyad (Allel) leads requirements and business rules. **Status:** complete; group acceptance confirmed by Omar on 19 October 2026. Riyad supplied the requirements and business-rule draft; wording and source references were corrected during consolidation.

## Stakeholders

Our analysis covers the whole marketplace, with additional roles for UC3. The source column records stated facts. We have identified the resulting needs and dependencies separately from operational duties that remain unassigned.

| ID | Stakeholder | Source facts | Needs and responsibilities | Depends on |
| --- | --- | --- | --- | --- |
| ST-01 | Local food producers | Forty SMEs have varied technical skills. They need product listings, seasonal updates, order visibility, at least 48 hours to prepare orders and weekly settlements. UC3 asks the responsible producer for information about an incident. [C pp1-2; U p3] | Manage products without extensive training, prepare orders and understand payments. Provide product details and incident information. | Customers for orders; the marketplace for order information, settlements and incident contact. Investigation depends on the producer's information. |
| ST-02 | Young professionals and families | They want local produce but struggle to visit multiple farm shops during limited opening hours. [C p1] | Convenient purchasing, clear product information and fulfilment arrangements. If affected by an incident, receive appropriate information. [C p2; U p3] | Producers for accurate product information and fulfilment; the marketplace for purchasing and quality notifications. |
| ST-03 | Community group buyers | Educational institutions, care facilities and voluntary organisations need local catering suppliers but struggle to find reliable, consistent sources. [C p1] | Find dependable suppliers and understand order commitments. Share the general customer requirements, including incident notification when affected. [C p2; U p3] | Producers for dependable supply; the marketplace for supplier/product information, order coordination and traceability. |
| ST-04 | Independent restaurants and cafes | They want local ingredients but managing several small suppliers creates excessive administration. [C p1] | Reduce purchasing administration while retaining clear supplier responsibilities. Share general customer and incident-information needs. [C p2; U p3] | Producers for ingredients; the marketplace for multi-vendor ordering, payment and supplier-specific information. |
| ST-05 | Bristol Regional Food Network | The network connects producers and customers within twenty miles of Bristol. The platform calculates its 5% commission and supports sustainability, waste reduction and community education. [C pp1-2] | Sustain the marketplace and its community objectives. Maintaining participation and trust is an inferred organisational concern. | Producers and customers for participation; marketplace operations for payments, traceability and community features. Internal staffing is unspecified. |
| ST-06 | Marketplace administrator | An administrator is one of the roles allowed to report a potential quality or safety issue. [U p3] | Raise an issue relating to a sold product. Further investigation, suspension and follow-up duties are not explicitly assigned to this role. | The incident process for recording the report and identifying the product. Any broader authority needs clarification. |
| ST-07 | Authorised marketplace representative | After the required actions, this representative reviews the incident, closes it or requests further action. [U p3] | Make an informed final decision. Access to incident evidence, completed actions and notification outcomes is an inferred need supporting that decision. | The responsible producer and incident-handling process for information; recorded action and notification outcomes for review. |

## UC3 role distinctions

- A **reporter** may be a customer, producer or administrator. It is a role in this process, not a new organisation.
- An **affected customer** has an order containing the product involved. They may be different from the person who reported the issue. Which order statuses count still needs agreement.
- The **responsible producer** supplies information about the product and incident.
- The administrator and authorised representative could be the same person, but the brief does not confirm this. We have kept their responsibilities distinct pending agreement.

Our strategic model uses a shared Customer participant for the three customer segments, while this analysis retains their different needs. The stakeholder list does not represent seven separate workflows.

## External interactions

The supplied use cases name an external or simulated payment service [U p2] and certification verification service [U p1]. These are supporting external actors for the enterprise view. UC3 requires notifications and recorded results; a separate notification provider is a possible implementation choice, not a named stakeholder requirement.

## Questions to resolve

1. Who investigates, decides whether there is genuine risk, authorises suspension and handles failed notifications? [U p3 leaves these duties unassigned.]
2. Can the marketplace administrator also act as the authorised final reviewer?
3. How will rapid customer protection be balanced with an evidence-based investigation and proportionate suspension? This is a potential tension inferred from the no-risk and confirmed-issue outcomes, not an agreed policy.
4. Does an incident with no genuine risk still require the authorised representative's final review? U p3 describes both early no-risk closure and later authorised review without explaining their relationship.
5. When is suspension appropriate, which order statuses count as affected, and what producer-response and failed-contact policies should apply? U p3 does not prescribe these details.

## UC3 functional requirements

These requirements concern quality or safety issues relating to products sold through the marketplace. They support the customer, producer, administrator and authorised representative roles identified above.

| ID | Requirement | Source/page |
| --- | --- | --- |
| FR1 | Allow a customer, producer or marketplace administrator to report a potential food-quality or safety issue. | U p3 |
| FR2 | Create an incident record. | U p3 |
| FR3 | Identify the affected product. | U p3 |
| FR4 | Retrieve the producer's information. | U p3 |
| FR5 | Identify orders containing the affected product. | U p3 |
| FR6 | Contact the responsible producer for further information. | U p3 |
| FR7 | Support closure if no genuine risk is identified, or escalation if customers could be affected, based on the information received. Closure authority remains a question above. | U p3 |
| FR8 | Temporarily suspend the product from sale if the issue is confirmed and suspension is appropriate. | U p3 |
| FR9 | Identify all customers affected by the issue. | U p3 |
| FR10 | Send appropriate notifications to affected customers. | U p3 |
| FR11 | Record the result of each notification, including failures. | U p3 |
| FR12 | Identify failed notifications and support alternative communication or manual follow-up. | U p3 |
| FR13 | Have an authorised marketplace representative review the incident after required actions are completed. | U p3 |
| FR14 | Allow the authorised representative to close the incident or request further action. | U p3 |

## Enterprise requirements

These cover the whole marketplace for strategic analysis. They do not expand the group's detailed implementation beyond its selected UC3 scope. ER1 describes geographical business context, not an agreed automatic rejection rule for customers outside the area.

| ID | Requirement | Source/page |
| --- | --- | --- |
| ER1 | Connect local producers with consumers within a 20-mile radius of Bristol city centre. | C p1 |
| ER2 | Allow producers to list products with names, descriptions, prices and availability timeframes. | C p1 |
| ER3 | Support seasonal inventory updates and give producers incoming-order visibility with a minimum 48-hour lead time to prepare products. | C pp1-2 |
| ER4 | Support product browsing by category and searching for specific items. | C p2 |
| ER5 | Display harvest dates, farm origin and seasonal availability information. | C p2 |
| ER6 | Process single-vendor and multi-vendor orders, including supplier-specific delivery and collection arrangements. | C p2 |
| ER7 | Process payments securely, distribute payments to producers according to agreed timeframes, and calculate the network's 5% commission automatically. | C p2 |
| ER8 | Support weekly payment settlements and maintain transparent financial audit trails suitable for tax reporting and business accounting. | C p2 |
| ER9 | Display organic certification, allergen warnings and best-before dates, and link customers, products and producers for traceability. | C p2 |
| ER10 | Calculate food miles using postcode-based distances. | C p2 |
| ER11 | Support surplus-produce announcements and last-minute discounts to reduce food waste. | C p2 |
| ER12 | Allow producers to share seasonal recipes, storage guidance and farm stories. | C p2 |
| ER13 | Allow producers to manage listings and seasonal updates without extensive technical knowledge or training. | C p1 |
| ER14 | Ensure financial transactions comply with applicable data-protection and financial-services requirements. | C p2 |

ER3's minimum lead time, ER7's commission rate and ER8's settlement frequency are explicit business constraints. ER13 and ER14 are quality and compliance requirements; they are not separate business processes.

## UC3 business rules

The rules below distinguish explicit scenario requirements from our interpretations. Staff permissions, automatic retries and response deadlines remain open decisions.

| ID | Rule | Basis/source |
| --- | --- | --- |
| BR1 | Identify and link the relevant product as part of initial incident handling. This does not prescribe rejecting a report before identification is complete. | Source-based; U p3 |
| BR2 | Trace the product to its responsible producer and the customer orders that contained it. | Source-based; U p3 |
| BR3 | Treat a report as a potential issue until the information gathered supports a risk decision; a report alone does not establish a confirmed risk. | Interpretation of the investigation and confirmation sequence; U p3 |
| BR4 | An incident may be closed if no genuine risk is identified. The authority and review needed for this route remain unresolved. | Source-based outcome; authority unresolved; U p3 |
| BR5 | Escalate the incident if customers could be affected. | Source-based; U p3 |
| BR6 | If an issue is confirmed, temporarily suspend the product from further sale where appropriate. | Source-based; U p3 |
| BR7 | Identify the affected customers for incident notifications rather than assuming every marketplace customer is affected. | Interpretation of targeted traceability; U p3 |
| BR8 | Record every notification outcome so failures can be identified. | Source-based; U p3 |
| BR9 | Identify failed notifications and enable alternative communication or manual follow-up. Automatic routing and retry policies are not specified. | Source-based; U p3 |
| BR10 | At the final review after required actions, an authorised marketplace representative decides whether to close the incident or request further action. The early no-risk route remains a clarification question. | Source-based; U p3 |
| BR11 | Maintain links between customers, products, producers and relevant orders to support rapid communication about quality or safety issues. | Source-based; C p2; U p3 |

## Enterprise processes and responsibilities

**S1-02 owner:** Omar. **Reviewer:** Riyad (Allel). **Status:** complete; group acceptance confirmed by Omar on 19 October 2026.

We grouped the enterprise into nine major activities, each with a business outcome. Forms, database lookups, notifications and retries will be detailed within the relevant operational processes. The activities cover the whole enterprise and do not form a fixed sequence for every customer.

Business responsibilities below distinguish named participants from functions performed by the marketplace system. A system function does not imply a new staff department or a separate software service.

| ID | Process and intended outcome | Responsibility | Information and interactions | Requirements and sources |
| --- | --- | --- | --- | --- |
| P01 | **Manage product catalogue and availability:** keep valid product information, prices, stock and seasonal availability available for purchasing. | Producers submit and update information; the marketplace validates, publishes and applies availability changes. | Supplies discovery and order checks; receives stock changes after successful purchases and sale restrictions from confirmed incidents. Certification claims involve an external or simulated verification service. | ER2, ER3, ER5, ER9, ER13; C pp1-2; U pp1-2 |
| P02 | **Support product discovery and selection:** help customers find suitable products and assemble a purchase selection. | Customers browse, search and select; the marketplace presents categories and product information. | Reads the catalogue, including origin, harvest and seasonal details; supplies selections to order processing. All three customer segments use this activity. | ER4, ER5; C p2; U p2 |
| P03 | **Coordinate orders and fulfilment arrangements:** produce coherent marketplace and producer-specific orders with clear delivery or collection responsibilities. | Customers review, confirm or amend selections. Producers receive orders and prepare products. The marketplace coordinates order records and supplier information. A delivery operator is not specified. | Uses availability and payment outcomes; provides order information with the minimum 48-hour preparation lead time. Retains customer-product-producer purchase links needed for traceability. | ER3, ER6, ER9; C p2; U p2 |
| P04 | **Process customer payments and allocate amounts:** obtain a payment outcome, calculate each producer's amount and the network's 5% commission. | Customers submit payment and can retry a declined payment; the marketplace calculates allocations and handles payment outcomes. | Uses an external or simulated payment service. Success enables order confirmation, stock updates and producer notifications; transaction and allocation records feed settlement. | ER7, ER14; C p2; U p2 |
| P05 | **Settle producer payments and maintain financial records:** provide weekly settlements with transparent accounting and tax-reporting audit trails. | Producers receive settlements; the marketplace distributes payments and maintains financial records. Internal staff ownership is unspecified. | Uses transaction, producer-allocation and commission records. A separate payout provider is not prescribed. | ER7, ER8, ER14; C p2 |
| P06 | **Manage quality incidents and customer traceability:** investigate reported issues, contain confirmed risks where appropriate, communicate with affected customers and resolve incidents. | Customers, producers or administrators can report. The responsible producer supplies information. An authorised representative performs final review. Investigation, suspension and follow-up staff duties remain unresolved. | Uses product, producer and historical order/customer links. May suspend sales; identifies affected customers, records notification outcomes and supports alternative/manual follow-up. The no-risk and further-action paths must remain visible in the later detailed scope. | FR1-FR14, ER9; C p2; U p3 |
| P07 | **Produce environmental information:** calculate postcode-based food miles to support sustainability reporting. | A marketplace reporting function; human ownership is unspecified. | Uses relevant postcode/location information. The precise calculation inputs and any external distance service are design decisions. | ER10; C p2 |
| P08 | **Communicate surplus offers:** publicise surplus produce and last-minute discounts to reduce waste. | A marketplace communication function. Who creates or approves offers is not specified; assigning this to producers would be a proposal. | Relates to product availability, pricing and customer discovery. How last-minute offers interact with the preparation lead time needs clarification. | ER11; C p2 |
| P09 | **Share educational and community content:** make recipes, storage guidance and farm stories available to strengthen community connections. | Producers supply content; the marketplace enables sharing. Moderation responsibility is unspecified. | Shares producer content with the community. Linking content to catalogue products or seasons is a possible design choice. | ER12; C p2 |

### Relationships and enterprise boundaries

- **Purchasing:** P01 supplies product information to P02 and P03. P02 supplies selections to P03. P03 and P04 exchange order/payment information; payment success supports confirmed orders, stock changes and producer notifications.
- **Financial settlement:** P04 supplies transaction and allocation records to P05. Payment at checkout and weekly settlement have different outcomes and timing, so they remain separate activities.
- **Quality response:** P06 uses the product/producer information associated with P01 and purchase links retained by P03. Appropriate suspension affects P01's sale availability. Customer communication and authorised review belong to the incident response.
- **Supporting activities:** P07, P08 and P09 support sustainability, waste reduction and community education. They are not mandatory steps in every purchase. Product links for these activities are analysis relationships, not prescribed interfaces.
- **External participants:** customers and producers interact with the marketplace. Payment and certification services are external or simulated interactions explicitly named in U pp1-2. A separate notification provider, logistics company or mapping service is not specified by the case.
- **Cross-cutting requirements:** ER1 defines business context; ER13 applies to producer-facing product management; ER14 applies to financial processing. These are scope or quality constraints, not extra processes.

### UC3 implementation boundary

P06 is the selected area for detailed implementation. The agreed split is **A: investigation and product containment** and **B: affected-customer communication and resolution**. Dr Khoa agreed the A/B split on 19 October, as reported by Omar on 24 October in [decision notes](meeting-notes.md). The [written scope](functional-scope.md) sets out sequential A to B coordination and return routes. The build pairs and technical handover are agreed. The local Camunda runs verified the handover. Early no-risk closure authority and operational permissions remain open.

The other processes establish the strategic enterprise context. Their presence in this inventory does not commit the group to implementing all of UC1, UC2 or the whole marketplace for Task 1. Historical order data and simulated notifications remain proposed support for UC3, subject to scope agreement.

Specific staff ownership remains unresolved where the sources do not assign it. The relationship between last-minute surplus offers and the minimum preparation lead time is also open. The strategic model keeps these decisions separate from the responsibilities and rules established in the sources.

## Review

Omar confirmed the group's acceptance of the combined stakeholder, requirements and business-rule analysis and the enterprise process inventory on 19 October 2026. S1-01 and S1-02 are complete and form the agreed starting point for the strategic BPMN.

The clarification questions above remain open, including no-risk closure authority and unassigned operational duties. Omar added Dr Khoa's 19 October A/B decision to the notes on 24 October. The simulator runs locally. Its use in the assessed demo and the operating rules above still need confirmation.

## Sources

- **C:** *Case Study - v2*, Bristol Regional Food Network - Digital Marketplace, pp1-2. UWE module materials.
- **U:** *Task 1 - Use Cases*, pp1-3; selected UC3 on p3. UWE module materials.


## Delivery traceability

Migrated from the planning record on 2 November 2026. This maps requirements to planned delivery tasks; it does not mark later implementation complete. Current status, estimates and dependencies are in the [Jira backlog](https://omarfrouh.atlassian.net/jira/software/projects/DESD40/boards/1/backlog).

Omar and Hakim worked on operational A, including the traceability lookup. Isam built the B model and Forms. Riyad built the B workers, shared SQLite setup and simulated notification integration. The [operational traceability notes](operational-traceability.md) link the requirements to the current implementation and local checks.

| Source requirement | Proposed responsibility and task links | Acceptance check |
|---|---|---|
| A customer, producer or marketplace administrator can report a potential issue; create an incident record and identify the product | A scope S1-05. Operational A DESD40-23 and DESD40-57, with execution in DESD40-29/30 | Each reporting role can create an incident linked to the correct issue and product. |
| Retrieve producer information and determine which orders contained the affected product | Omar's traceability component S2-09/S3-04 and operational A integration | The lookup returns the correct producer and affected orders, excluding unrelated records. |
| Contact the responsible producer for further information | Operational A DESD40-23 and DESD40-57, with execution in DESD40-29/30 | Producer information is collected, linked to the incident and available to the investigator. |
| Support no-genuine-risk closure or escalation when customers could be affected | A scope S1-05 and operational A S3-02. Agree closure responsibility across A and B | Both closure and escalation routes work, with the agreed review and decision recorded. |
| Temporarily suspend further sale where appropriate for a confirmed issue | Operational A S2-12/S3-02 | A confirmed issue changes the product sale status when suspension is appropriate; a report alone does not suspend it. |
| Identify all affected customers and send appropriate notifications | Omar supplies traceability. Operational B S2-13/S3-03. Riyad supports notification integration in S2-10/S3-05 | Notifications target the affected customers, with traceable links to their orders. |
| Record the result of each notification | Operational B S2-13/S3-03 and notification integration S3-05 | Individual notification outcomes are available, including mixed successes and failures. |
| Failed notifications permit alternative communication or manual follow-up | Operational B S3-03/S3-07. Riyad provides controlled failure responses if simulation is agreed | Failed recipients can be followed up while successful notification results are retained. |
| After required actions, an authorised representative reviews and closes or requests further action | Operational B DESD40-24 and DESD40-58, with execution in DESD40-31. Investigation returns to A and communication stays in B | The authorised representative can close the incident or request further action after reviewing the required evidence. |
| Maintain customer-product-producer traceability links | Omar S2-09/S3-04; Riyad S2-08/S3-08; all model leads S3-10 | Product, producer, purchase and affected-customer records remain linked through incident handling. |

The local Camunda setup uses fictional historical orders and a notification simulator. It records simulator acceptance separately from evidence of customer contact. Use of those fixtures in the assessed demo still needs confirmation.

**Open operating rules:** producer response deadlines, retry policy, follow-up channels and the treatment of cancelled or refunded purchases. The current Camunda implementation uses a call activity for the A-to-B handover.

**Completed Sprint 1 scope:** business analysis, strategic BPMN, the two candidate functionalities in one shared scope document, product backlog, sprint plan, README/access information and evidence of group activity and contributions. Implementation follows in Sprints 2 and 3.
