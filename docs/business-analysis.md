# Business analysis

Group 40 | Use Case 3: Food Quality Incident and Customer Traceability

**S1-01:** Omar leads stakeholder analysis; Riyad (Allel) leads requirements and business rules. **Status:** combined draft, 19 October 2026; group review pending. Riyad supplied the requirements and business-rule draft; wording and source references have been corrected during consolidation.

## Stakeholders

The analysis covers the whole marketplace, with additional roles for UC3. The source column records stated facts. Needs and dependencies express their business implications; they do not allocate unconfirmed operational duties.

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
- The administrator and authorised representative could be the same person, but the brief does not confirm this. Keep their responsibilities distinct until agreed.

The three customer segments can share a Customer role in later models while retaining their different needs. These rows do not imply seven separate workflows.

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

Source-based rules restate the supplied scenario. Interpretations are identified below and need group agreement. They do not establish additional staff permissions, automatic retries or response deadlines.

| ID | Rule | Basis/source |
| --- | --- | --- |
| BR1 | Identify and link the relevant product as part of initial incident handling. This does not prescribe rejecting a report before identification is complete. | Source-based; U p3 |
| BR2 | Trace the product to its responsible producer and the customer orders that contained it. | Source-based; U p3 |
| BR3 | Treat a report as a potential issue until the information gathered supports a risk decision; a report alone does not establish a confirmed risk. | Interpretation of the investigation and confirmation sequence; U p3 |
| BR4 | An incident may be closed if no genuine risk is identified. Confirm the authority and review needed for this route. | Source-based outcome; authority unresolved; U p3 |
| BR5 | Escalate the incident if customers could be affected. | Source-based; U p3 |
| BR6 | If an issue is confirmed, temporarily suspend the product from further sale where appropriate. | Source-based; U p3 |
| BR7 | Identify the affected customers for incident notifications rather than assuming every marketplace customer is affected. | Interpretation of targeted traceability; U p3 |
| BR8 | Record every notification outcome so failures can be identified. | Source-based; U p3 |
| BR9 | Identify failed notifications and enable alternative communication or manual follow-up. Automatic routing and retry policies are not specified. | Source-based; U p3 |
| BR10 | At the final review after required actions, an authorised marketplace representative decides whether to close the incident or request further action. The early no-risk route remains a clarification question. | Source-based; U p3 |
| BR11 | Maintain links between customers, products, producers and relevant orders to support rapid communication about quality or safety issues. | Source-based; C p2; U p3 |

## Review

The combined stakeholder and requirements draft is ready for group review. Riyad should check the consolidated wording; Isam and Hakim should check coverage against both proposed UC3 functionalities. Record actual corrections and review results before closing S1-01. Tutor agreement on the two detailed functionality boundaries remains pending.

## Sources

- **C:** *Case Study - v2*, Bristol Regional Food Network - Digital Marketplace, pp1-2. UWE module materials.
- **U:** *Task 1 - Use Cases*, pp1-3; selected UC3 on p3. UWE module materials.
