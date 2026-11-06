# Strategic Dependency model: dependency table

Read each row as **Depender depends on Dependee for Dependum**. G = goal; T = task; R = resource; Q = quality (softgoal expectation). C = Case Study v2, U = Task 1 Use Cases, BA = business analysis, FS = functional scope. PDF page numbers are used. Full constraints and consequences are in the native model Properties.

Open the [native SD model](../models/strategic-sd.txt) in [piStar](https://www.cin.ufpe.br/~jhcp/pistar/tool/) using **File → Load Model**. The `.txt` file contains piStar-native JSON. BRFN represents the marketplace organisation, including staff and software. This is an iStar 2.0 SD view with five actors, eighteen dependencies and no internal SR breakdown. Quality represents the brief's softgoal expectations.

D04 includes at least 48 hours’ preparation notice. D15 is the customer’s confirmed basket and acceptance of the fulfilment arrangements presented by BRFN; BRFN creates the marketplace and producer order records. D18 expresses customer reliance on producer readiness, supported by marketplace coordination, without implying direct communication.

Validation: native import, save and reimport passed in an offline copy of the official piStar editor; all eighteen dependency directions were checked against native endpoints and this table. The taught notation version remains unconfirmed because the module-specific i* lecture files/relevant book chapters were unavailable. The model adopts the [official iStar 2.0 guide](https://arxiv.org/html/1605.07767). This is an AI-assisted draft, not tutor approval; the strategic BPMN is unchanged.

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
| D15 | BRFN organisation | Customer | Confirmed order and fulfilment choices | Resource | U p2; BA ER6; BA ST-05 | Choose; Basket; Pay |
| D16 | BRFN organisation | Payment service | Process submitted payments | Task | U p2; C p2; BA ER7 | Pay; RequestPayment; PaymentResult |
| D17 | BRFN organisation | Certification service | Verify claimed certification | Task | U p1; BA ER9 | Publish; CertRequest; CertResult |
| D18 | Customer | Local food producer | Orders ready as agreed | Goal | C p2; U p2; BA ER6; BPMN Prepare | Prepare; Ready |
