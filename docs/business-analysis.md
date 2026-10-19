# Business analysis

Group 40 | Use Case 3: Food Quality Incident and Customer Traceability

**S1-01:** Omar leads stakeholder analysis; Riyad (Allel) leads requirements and business rules. **Status:** stakeholder draft, 19 October 2026. Member review and the business-rule section are pending.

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

## Requirements and business rules

Riyad's section is pending. Add the source/page, relevant stakeholder and any uncertainty for each rule. Keep stated requirements separate from proposed policies.

## Review

Omar's understanding check, Riyad's cross-check and the Isam/Hakim review are pending. S1-01 remains open until the requirements section and group review are completed.

## Sources

- **C:** *Case Study - v2*, Bristol Regional Food Network - Digital Marketplace, pp1-2. UWE module materials.
- **U:** *Task 1 - Use Cases*, pp1-3; selected UC3 on p3. UWE module materials.
