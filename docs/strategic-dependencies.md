# Strategic Dependency model: dependency table

## Which i* file to use

[`models/strategic_sd-sr.txt`](../models/strategic_sd-sr.txt) is the main UC3 i* file. It combines the Strategic Dependency and Strategic Rationale views, and its dependency IDs D01–D16 are the ones cited in the operational models, the [operational traceability](operational-traceability.md), the [LESP evaluation](lesp-evaluation.md) and the [Task 2 readiness document](task-2-readiness.md). The older component files [`strategic-sd.txt`](../models/strategic-sd.txt) and [`strategic-sr.txt`](../models/strategic-sr.txt) are kept as history and marked as superseded.

## UC3 roles and where they appear in the BPMN

| i* actor (combined model) | Operational A | Operational B |
| --- | --- | --- |
| Customer | *Customer (reporter)* pool | *Affected customers* pool |
| Local food producer | *Local food producer* pool | — |
| Marketplace administrator | *Marketplace administrator* lane: `RegisterReport` | — |
| A investigator | *A investigator* lanes: `Assess`, `EvidenceReview`, `ReviewProducerWait`, `ReviewFollowUp`, `ResolveBContract`, plus the exception and recovery tasks `ClarifyProduct`, `MissingProducer`, `LookupProblem`, `ProducerContactProblem`, `RecordRestrictionFailure` and `RecoverFollowUpDecision` | — |
| A containment approver (D15) | *Authorised decisions* lane: `ApproveRestriction` | — |
| Authorised reviewer (D13) | *Authorised decisions* lane: `EarlyReview`; inside it, the *Authorised early reviewer* lane: `DecideEarlyClosure` (early no-risk closure in A) | *Authorised reviewer* lane: `AuthorisedReview` |
| B coordinator | — | *B coordinator* lane: `PrepareCommunication`, `FollowUpContact`, `RecoverOpenCase` |
| BRFN (organisation) | *Marketplace automation* lanes (service tasks) and *Staff recovery* lanes | *Marketplace automation* lane |

The containment approver and the authorised reviewer stay separate: approving a suspension (D15) is not the same authority as closing the case or requesting more work (D13).

## UC3 scope

The UC3 model covers the actors and dependencies of a food-quality incident: reporting, investigation, containment, customer communication and authorised review. The *Payment service* and *Certification service* belong to the payment and listing processes (E16 and E17 below). Neither takes part in incident handling, so they are not in the UC3 SD/SR.

## Earlier enterprise dependency table

This table records the earlier enterprise SD and refers to the [strategic BPMN at that stage](https://github.com/OmarFrouh/DaESD-Group-40/blob/6ce2210b04754e04c2629b5b3e9e6eab145d80fe/models/strategic.bpmn). To avoid a clash with the UC3 IDs, its dependencies are numbered E01–E18 (they were D01–D18 in earlier versions of this file). The [strategic model notes](strategic-model.md) map the simplified enterprise view to the process inventory and the UC3 operational models.

Read each row as **Depender depends on Dependee for Dependum**.

**Types:** G = Goal; T = Task; R = Resource; Q = Quality (softgoal).

**Sources:** C = Case Study v2; U = Task 1 Use Cases; BA = business analysis; FS = functional scope.

| ID | Depender | Dependee | Dependum | Type | Source justification | BPMN stage |
|---|---|---|---|---|---|---|
| E01 | BRFN organisation | Local food producer | Listing & availability data | Resource | C pp1-2; U p1; BA ER2/3/5/9/11 | Publish; ProducerProductUpdate |
| E02 | Local food producer | BRFN organisation | Local customers reached | Goal | C p1 producer market-reach problem; BA ST-01/05 | Publish; Choose; Pay |
| E03 | Local food producer | BRFN organisation | Easy product updating | Quality | C p1; BA ER13 | Publish |
| E04 | Local food producer | BRFN organisation | Paid-order details with ≥48-hour preparation notice | Resource | C pp1-2; U p2; BA ER3/6 | Pay; Released; Prepare |
| E05 | Local food producer | BRFN organisation | Weekly payment received | Goal | C p2; BA ER7/8 | Pay; Settle; SettlementOutcome |
| E06 | Local food producer | BRFN organisation | Settlement records | Resource | C p2; BA ER8 | Settle; SettlementOutcome |
| E07 | BRFN organisation | Local food producer | Incident evidence | Resource | U p3; BA FR6; FS A sections 3-7 | Resolve; InvestigationRequest; ProvideIncidentInformation; ProducerInformation |
| E08 | BRFN organisation | Local food producer | Recipes, guidance & stories | Resource | C p2; BA ER12 | ShareStories; ProducerCommunityContent |
| E09 | Customer | BRFN organisation | Published product information | Resource | C p2; U p1/2; BA ER4/5/9/11 | Publish; Choose |
| E10 | Customer | BRFN organisation | Purchases coordinated | Goal | C p2; U p2; BA ER6/7 | Choose; Pay |
| E11 | Customer | BRFN organisation | Convenient local purchasing | Quality | C p1 customer segments; C p2; BA ST-02/03/04 | Choose; Pay |
| E12 | Customer | BRFN organisation | Secure transactions | Quality | C p2; BA ER7/14 | Pay; Settle |
| E13 | Customer | BRFN organisation | Affected customers informed | Goal | C p2; U p3; BA FR9-14; FS B | Resolve; AffectedCustomerNotice |
| E14 | Customer | BRFN organisation | Published community content | Resource | C p2; BA ER12; BPMN customer/content documentation | ShareStories; Choose (optional access) |
| E15 | BRFN organisation | Customer | Confirmed order and fulfilment choices | Resource | U p2; BA ER6; BA ST-05 | Choose; Pay (reviewed order confirmed before payment) |
| E16 | BRFN organisation | Payment service | Process submitted payments | Task | U p2; C p2; BA ER7 | Pay; RequestPayment; PaymentResult |
| E17 | BRFN organisation | Certification service | Verify claimed certification | Task | U p1; BA ER9 | Publish; CertRequest; CertResult |
| E18 | Customer | Local food producer | Orders ready as agreed | Goal | C p2; U p2; BA ER6; BPMN Prepare | Prepare; Ready |
