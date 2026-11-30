# Strategic Dependency model: dependency table

This table records the earlier enterprise SD and refers to the [strategic BPMN at that stage](https://github.com/OmarFrouh/DaESD-Group-40/blob/6ce2210b04754e04c2629b5b3e9e6eab145d80fe/models/strategic.bpmn). The [combined UC3 SD/SR](../models/strategic_sd-sr.txt) is the current reference for UC3. Its dependency IDs belong to the UC3 model. The D01–D18 IDs below belong to the earlier enterprise table. The [strategic model notes](strategic-model.md) map the simplified enterprise view to the process inventory and the UC3 operational models.

Read each row as **Depender depends on Dependee for Dependum**.

**Types:** G = Goal; T = Task; R = Resource; Q = Quality (softgoal).

**Sources:** C = Case Study v2; U = Task 1 Use Cases; BA = business analysis; FS = functional scope.

| ID | Depender | Dependee | Dependum | Type | Source justification | BPMN stage |
|---|---|---|---|---|---|---|
| D01 | BRFN organisation | Local food producer | Listing & availability data | Resource | C pp1-2; U p1; BA ER2/3/5/9/11 | Publish; ProducerProductUpdate |
| D02 | Local food producer | BRFN organisation | Local customers reached | Goal | C p1 producer market-reach problem; BA ST-01/05 | Publish; Choose; Pay |
| D03 | Local food producer | BRFN organisation | Easy product updating | Quality | C p1; BA ER13 | Publish |
| D04 | Local food producer | BRFN organisation | Paid-order details with ≥48-hour preparation notice | Resource | C pp1-2; U p2; BA ER3/6 | Pay; Released; Prepare |
| D05 | Local food producer | BRFN organisation | Weekly payment received | Goal | C p2; BA ER7/8 | Pay; Settle; SettlementOutcome |
| D06 | Local food producer | BRFN organisation | Settlement records | Resource | C p2; BA ER8 | Settle; SettlementOutcome |
| D07 | BRFN organisation | Local food producer | Incident evidence | Resource | U p3; BA FR6; FS A sections 3-7 | Resolve; InvestigationRequest; ProvideIncidentInformation; ProducerInformation |
| D08 | BRFN organisation | Local food producer | Recipes, guidance & stories | Resource | C p2; BA ER12 | ShareStories; ProducerCommunityContent |
| D09 | Customer | BRFN organisation | Published product information | Resource | C p2; U p1/2; BA ER4/5/9/11 | Publish; Choose |
| D10 | Customer | BRFN organisation | Purchases coordinated | Goal | C p2; U p2; BA ER6/7 | Choose; Pay |
| D11 | Customer | BRFN organisation | Convenient local purchasing | Quality | C p1 customer segments; C p2; BA ST-02/03/04 | Choose; Pay |
| D12 | Customer | BRFN organisation | Secure transactions | Quality | C p2; BA ER7/14 | Pay; Settle |
| D13 | Customer | BRFN organisation | Affected customers informed | Goal | C p2; U p3; BA FR9-14; FS B | Resolve; AffectedCustomerNotice |
| D14 | Customer | BRFN organisation | Published community content | Resource | C p2; BA ER12; BPMN customer/content documentation | ShareStories; Choose (optional access) |
| D15 | BRFN organisation | Customer | Confirmed order and fulfilment choices | Resource | U p2; BA ER6; BA ST-05 | Choose; Pay (reviewed order confirmed before payment) |
| D16 | BRFN organisation | Payment service | Process submitted payments | Task | U p2; C p2; BA ER7 | Pay; RequestPayment; PaymentResult |
| D17 | BRFN organisation | Certification service | Verify claimed certification | Task | U p1; BA ER9 | Publish; CertRequest; CertResult |
| D18 | Customer | Local food producer | Orders ready as agreed | Goal | C p2; U p2; BA ER6; BPMN Prepare | Prepare; Ready |
