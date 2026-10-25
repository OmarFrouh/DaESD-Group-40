# Group 40 product backlog

Updated 24 October 2026. Use Case 3: Food Quality Incident and Customer Traceability.

This is our full Task 1 backlog. The [Sprint 1 board](https://github.com/users/OmarFrouh/projects/3/views/1) contains the 14 foundation and Sprint 1 tasks. Later tasks stay here until we plan the relevant sprint. Checkboxes record completed work; unchecked items are still to do.

## Scope and responsibilities

We jointly developed the strategic BPMN. Omar handled editing and publication. The sections are Omar: enterprise overview, catalogue and browsing (P01-P02); Riyad: orders, payments, commission and settlements (P03-P05); Isam: quality incidents and traceability (P06); Hakim: food miles, surplus offers and community content (P07-P09).

For Sprint 1, Omar leads stakeholder and enterprise analysis, backlog, sprint planning and README coordination. Riyad (Allel) leads requirements and business rules, source checks and coordination of the strategic review. Isam leads the UC3 rationale and functionality A scope. Hakim leads functionality B scope and agrees the A/B boundary with Isam. Each member retains their strategic BPMN section above.

Later model ownership remains Omar: SD; Riyad: SR; Isam: operational A; Hakim: operational B. Completed SD/SR, detailed operational BPMNs and executable Camunda workflows are later sprint deliverables, not Sprint 1 completion requirements. [B p5]

Our proposed functionalities are **A: incident investigation and product containment** and **B: affected-customer communication and incident resolution**. We are proposing seeded historical orders and a notification simulator. Dr Khoa agreed the A/B split on 19 October, reported by Omar on 24 October. The written definitions, detailed policies and simulation approval remain outstanding; see [decision notes](meeting-notes.md).

## Sprint 1 files and remaining work

The Sprint 1 brief requires strategic BPMN, business analysis, two candidate functionality definitions, a product backlog and sprint plan, effective repository use, and evidence of group activity and contributions. The filenames below are our organisation of that evidence, not filenames prescribed by the brief. Files marked planned have not yet been created. [B pp5,7,14]

| File | Responsibility | Current position and work left |
|---|---|---|
| `docs/business-analysis.md` | Omar: stakeholders and enterprise analysis. Riyad: requirements, business rules and source references. | S1-01/S1-02 accepted on 19 October. Retain the accepted work; update it only for agreed review corrections or scope decisions. |
| `docs/functional-scope.md` | Isam: UC3 rationale and A. Hakim: B. Both agree the boundary. | Planned, not created. Complete both definitions, their connection, acceptance conditions and open questions under S1-04/05/06. |
| `docs/backlog.md` | Omar coordinates; everyone maintains their tasks. | The 52-task product backlog was published on 23 October in commit c58839d. Agree current priorities and update it after scope/review decisions. No separate `product-backlog.md` is needed. |
| [docs/sprint-1-plan.md](sprint-1-plan.md) | Omar coordinates; all four agree their capacity and tasks. | Draft on `omar/sprint-1-plan` in PR #15. Goal and 24-hour review window confirmed on 24 October; Riyad's PR review, individual hours and exact session/cut-off times remain outstanding under S1-08. |
| `README.md` | Omar | Exists. Keep links and opening instructions current as the remaining files are completed; check the review entry points. |
| `docs/meeting-notes.md` | Everyone supplies actual discussion and decisions. Riyad coordinates review notes; Omar records tutor guidance. | Records Dr Khoa's A/B decision and the 24 October planning arrangements. Add the walkthrough findings, peer checks and tutor feedback under S1-07/09/10. |
| `models/strategic.bpmn` | All four; Omar coordinates editing and publication. | Revised on 24 October with clearer UC3 routes and layout. Each member explains their section; peer review and agreement remain pending under S1-03/07. |
| `docs/contributions.md` | Each member confirms their entries; a teammate checks them. Omar coordinates the record. | Entries exist. Member confirmation and peer checks remain pending under R-04. |

R-01, R-03, S1-01 and S1-02 are complete. Preparing a file does not complete its review, and assigning the remaining work does not record it as done.

**Board position checked on 24 October:** 6 Todo, 4 In Progress, 4 Done. R-02, R-04, S1-03 and S1-08 are In Progress. S1-04/05/06/07/09/10 remain Todo. [PR #15](https://github.com/OmarFrouh/DaESD-Group-40/pull/15) is open, with Riyad requested and no review submitted at that check.

**Work order:** Omar's planning review and Isam/Hakim's scope drafts can proceed alongside one another. Isam prepares the rationale/A version of the shared scope file first; Hakim adds B to its current reviewed version. Riyad can begin model/source checks now and finishes scope alignment once both definitions are available. Contribution checks, access and tutor questions run alongside this work; the group then completes rehearsal and the actual review. The model can be reviewed while S1-03 is still In Progress.

**Shared files:** one editor at a time. Omar coordinates BPMN, README, backlog and contribution edits; members supply and confirm their evidence. Riyad records review findings; Omar appends actual tutor decisions to the same meeting-notes file at agreed times. Branches start from current `main` and are updated after relevant merges.

**Planning update, 24 October:** goal confirmed; reviews due within 24 hours by Sunday 25 October; stand-up and assessed review Monday 26 October; Sprint 1 submission Thursday 29 October. Exact times and submission method need checking. Lecturer access is not arranged. Dr Khoa approved A/B on 19 October; simulations remain unapproved. The board statuses are unchanged; remaining tasks still need their reviews.

### Omar: remaining Sprint 1 checklist

- [ ] Retain the confirmed goal and review window; finish selected-work priorities, individual capacity and exact times in `docs/sprint-1-plan.md`, then update the backlog. [S1-08]
- [ ] Keep the README and shared records linked to completed deliverables; coordinate lecturer access and submission arrangements with Riyad. [R-02, S1-10]
- [ ] Retain Dr Khoa's A/B approval and follow up simulations, detailed policies, exact times, submission method and lecturer access. [S1-09]
- [ ] Explain the enterprise overview and P01-P02, resolve feedback on that section, and update stakeholder/enterprise analysis if the review identifies a correction. [S1-03, S1-07]

### Riyad (Allel): remaining Sprint 1 checklist

- [ ] Check the accepted requirements, business rules and source references against the strategic model and both proposed functionality definitions; record any corrections. [S1-07]
- [ ] Coordinate the group walkthrough and cross-section review. Record the reviewed version, actual attendees, findings, decisions and action owners in `docs/meeting-notes.md`; verify completed corrections. [S1-03, S1-07]
- [ ] Check lecturer access and the repository submission procedure with Omar; prepare the file navigation for the review. [R-02, S1-10]
- [ ] Explain P03-P05 and resolve feedback on ordering, payments, commission and settlement. [S1-03, S1-07]

### Isam: remaining Sprint 1 checklist

- [ ] Write the case-backed UC3 rationale and functionality A definition in `docs/functional-scope.md`: trigger, outcome, participants, information, boundaries, business rules, alternatives and acceptance conditions. Preserve investigation, no-risk and escalation outcomes, and appropriate suspension. [S1-04, S1-05]
- [ ] Agree with Hakim what A passes to B, who handles no-risk closure and where further-action requests return. Record unanswered questions for tutor agreement. [S1-05, S1-06]
- [ ] Explain strategic P06, check its source coverage and resolve review findings. [S1-03, S1-07]

### Hakim: remaining Sprint 1 checklist

- [ ] Write functionality B in the same `docs/functional-scope.md`: affected customers, notifications, individual results, failed-contact follow-up, authorised review, closure/further action and acceptance conditions. [S1-06]
- [ ] Review A with Isam and agree the incoming information, shared responsibilities and further-action route so the pair has no gaps or unnecessary overlap. [S1-05, S1-06]
- [ ] Explain P07-P09 and resolve findings on food miles, surplus offers and community content. [S1-03, S1-07]

### All four: shared completion checks

- [ ] Confirm our actual available time and assigned work for the remaining sprint; agree the plan together. [S1-08]
- [ ] Confirm our own contribution entries and have another member check the linked evidence; record the reviewer and date after the check. [R-04]
- [ ] Review another member's section, understand the whole model and proposed scope, and rehearse our own explanation. [S1-07, S1-10]
- [ ] Participate in the scheduled stand-ups and confirmed Sprint 1 review; record feedback and owned follow-up work. [G-03, S1-10]

## Tracking work

Each task has an owner, reviewer, dependencies and completion criteria. We link files, commits and review results in the corresponding issue. We mark work Done after the completion checks and review. We update priorities after tutor feedback and agree estimates against our available time.

**Priority:** P0 = needed for an assessed deliverable; P1 = supporting quality or risk work. **Provisional size:** S = 15-45 minutes; M = 45-120 minutes; L = several sessions. Owners will revise these estimates during sprint planning.

**Review dates:** Sprint 1 assessed review/stand-up Monday 26 October; Sprint 1 submission Thursday 29 October, as confirmed by Omar. Exact times and submission method need checking. Sprint 2 review week begins 16 November; Sprint 3 review week begins 7 December, with later appointments unconfirmed. The final repository deadline is **before 14:00 UK time on 10 December 2026**, with no 48-hour late window.

The strategic BPMN, SD and SR use the shared business analysis. Operational A and B use the agreed functionality scope and feed changes back into the other models. Strategic BPMN is the Sprint 1 priority; completed SD/SR are assessed in Sprint 2.

Source references: **B** = Task 1 assessment brief (18 pages); **C** = Case Study - v2 (2 pages); **U** = Task 1 - Use Cases (3 pages); **M** = contribution matrix template; **S** = Module Schedule 2026-27. These are the supplied UWE module materials. The master plan contains the delivery schedule and full assessment checklist.

## Selected UC3: requirement coverage and ownership

This table links the UC3 requirements to our planned work. Isam coordinates F-A and Hakim coordinates F-B. Omar's proposed component is the traceability lookup; Riyad's is notification integration. We will agree their interfaces and boundaries in S2-08 after scope approval.

| Source requirement | Proposed responsibility and task links | Acceptance check |
|---|---|---|
| A customer, producer or marketplace administrator can report a potential issue; create an incident record and identify the product | Isam: S1-05, S2-05, S2-11-12, S3-02 | Each reporting role can create an incident linked to the correct issue and product. |
| Retrieve producer information and determine which orders contained the affected product | Omar's traceability component: S2-09/S3-04; Isam integrates in F-A | The lookup returns the correct producer and affected orders, excluding unrelated records. |
| Contact the responsible producer for further information | Isam: S2-05/S2-11, S3-02 | Producer information is collected, linked to the incident and available to the investigator. |
| Support no-genuine-risk closure or escalation when customers could be affected | Isam: S1-05/S3-02; both leads agree closure responsibility | Both closure and escalation routes work, with the agreed review and decision recorded. |
| Temporarily suspend further sale where appropriate for a confirmed issue | Isam: S2-12/S3-02; Allel checks integration | A confirmed issue changes the product sale status when suspension is appropriate; a report alone does not suspend it. |
| Identify all affected customers and send appropriate notifications | Omar supplies traceability; Hakim S2-13/S3-03; Allel S2-10/S3-05 supports notification integration | Notifications target the affected customers, with traceable links to their orders. |
| Record the result of each notification | Hakim and Allel: S2-13, S3-03/S3-05 | Individual notification outcomes are available, including mixed successes and failures. |
| Failed notifications permit alternative communication or manual follow-up | Hakim: S3-03/S3-07; Allel provides controlled failure responses | Failed recipients can be followed up while successful notification results are retained. |
| After required actions, an authorised representative reviews and closes or requests further action | Hakim: S2-06/S2-13/S3-03; both leads agree return-to-work responsibility | The authorised representative can close the incident or request further action after reviewing the required evidence. |
| Maintain customer-product-producer traceability links | Omar S2-09/S3-04; Allel S2-08/S3-08; all model leads S3-10 | Product, producer, purchase and affected-customer records remain linked through incident handling. |

**Implementation proposals to agree:** fictional preloaded historical orders; controllable simulated notification responses; a small shared support implementation appropriate to the taught environment. The lookup, individual notification results and follow-up will still execute. Notification results will distinguish provider acceptance from confirmed customer receipt.

**Open design decisions:** exact producer-response timers, retry counts/delays, contact channels, cancelled/refunded-order treatment, and the BPMN mechanism connecting F-A/F-B. We will record the chosen policies and confirm their assessment scope with the tutor.

**Sprint 1 scope:** business analysis, strategic BPMN, the two candidate functionalities in one shared scope document, product backlog, sprint plan, README/access information and evidence of group activity and contributions. Implementation follows in Sprints 2 and 3.

## R - Project foundation

### R-01 - Confirm group working agreement

**Owner:** Omar. **Reviewer:** all four. **Priority/size:** P0/S. **Depends on:** none.

- [x] Record the four members, agreed master-plan responsibilities and availability at every module practical, agreed on 19 October.
- [x] Record WhatsApp communication, GitHub decisions/artefacts, the next scheduled practical as the next working session, and all four members' commitment to attend.
- [x] Prepare the dated agreement and each person's next Sprint 1 action from the agreed decisions.
- [x] Agreement published to GitHub on 19 October; [commit 363674a](https://github.com/OmarFrouh/DaESD-Group-40/commit/363674af3b7113c1b3074df9265eda328cdcb45b).

**Output:** [team working agreement](https://github.com/OmarFrouh/DaESD-Group-40/blob/main/docs/team-agreement.md), published in GitHub. **R-01 complete.** [B pp5,7]

### R-02 - Verify and establish the shared repository

**Owner:** Omar. **Setup completed by:** Omar. **Access/submission follow-up:** Riyad (Allel). **Status:** In Progress. **Depends on:** none.

**Completed on 19 October:** Omar set up GitHub and sent invitations to all other group members. Repository creation is complete.

- [x] Set up the group GitHub repository - Omar.
- [x] Invite all other group members - Omar.
- [ ] Confirm lecturer access to the required repository and review evidence - Riyad with Omar.
- [ ] Confirm the repository submission procedure - Riyad with Omar.

**Verified on 19 October:** all four members have repository access; the README and ignore file are in place. **Still pending:** lecturer access and the repository submission procedure. R-02 remains in progress; Allel coordinates this follow-up. [B pp2,5-7]

### R-03 - Set up the shared task board

**Owner:** Omar. **Reviewer:** Allel. **Status:** Complete. **Depends on:** R-01.

- [x] Create Todo, In Progress and Done columns, with a `blocked` label for issues needing a decision or dependency.
- [x] Add and assign 14 tasks: R-01 to R-04 and S1-01 to S1-10. Each issue includes a reviewer, dependencies, priority, provisional estimate and completion checks.
- [x] Verify Omar has admin access and Allel, Isam and Hakim have write access to the private board.
- [x] Link the board from the repository README and record evidence/review conventions in the README and project description.

**Output:** [Sprint 1 board](https://github.com/users/OmarFrouh/projects/3/views/1) and [completed R-03 issue](https://github.com/OmarFrouh/DaESD-Group-40/issues/3). Files/commits and review results go in the relevant issue; decisions and tutor feedback go in the relevant project document, and personal evidence in `docs/contributions.md` as work is recorded. The board is ready; the remaining records are tracked as separate tasks.

Later S2/S3/F tasks remain in this product backlog and become issues when their sprint is planned. The Sprint 1 goal and review window are recorded; final capacity and priority checks remain under S1-08. [B pp5,7]

### R-04 - Record individual contributions

**Owner:** each member; Omar coordinates. **Reviewer:** another member. **Status:** In Progress. **Priority/size:** P0/S per member. **Depends on:** completed work and repository access.

- [x] Publish `docs/contributions.md` with Omar's initial setup and coordination entries.
- [ ] Each member confirms their recorded contributions and linked work.
- [ ] Another member checks each entry against the linked analysis, models, code or review.
- [ ] Resolve missing links or contribution disagreements.

**R-04 is in progress:** the [contribution record](https://github.com/OmarFrouh/DaESD-Group-40/blob/main/docs/contributions.md) contains Omar's setup, analysis and publishing entries, Riyad's requirements-draft entry, and all four members' strategic BPMN contributions. Member confirmation and contribution peer checks remain pending. R-04 remains open for these checks.

**Completion criteria:** each member has a confirmed contribution record checked by a teammate. Ongoing updates are covered by G-04; percentages are agreed in the final matrix. [B pp7,9,11-13]

## S1 - strategic analysis, candidate scope and planning

### S1-01 - Establish the stakeholder and business-rule register

**Owners:** Omar for stakeholder/enterprise analysis; Riyad (Allel) for requirements, business rules and source references. **Reviewer:** Isam and Hakim; all contribute. **Status:** Complete. **Priority/size:** P0/M initially, then refine. **Depends on:** none.

- [x] Record source-backed stakeholder needs in `docs/business-analysis.md`.
- [x] Expand source-backed stakeholders, needed outcomes, quality concerns, responsibilities and dependencies.
- [x] Record explicit business constraints, sources/pages and unresolved assumptions separately.
- [x] Discuss the findings with Allel and the scope leads; turn missing information into questions.

**Acceptance:** the group accepted this work on 19 October 2026, confirmed by Omar. The stakeholder analysis, FR1-FR14, ER1-ER14 and BR1-BR11 are accepted. See [business analysis](https://github.com/OmarFrouh/DaESD-Group-40/blob/main/docs/business-analysis.md).

**Completion criteria:** `docs/business-analysis.md` records stakeholders, requirements, sources and open questions. It supports the strategic BPMN and later SD/SR models. [B pp3,5; C pp1-2]

### S1-02 - Identify enterprise processes and responsibilities

**Owner:** Omar. **Reviewer:** Allel. **Status:** Complete. **Priority/size:** P0/M. **Depends on:** first S1-01 findings; iterate together.

- [x] List the enterprise's major business activities from C, their purpose and responsible actor/area.
- [x] Identify relationships between activities and relevant external services/organisations.
- [x] Agree a consistent high-level abstraction and distinguish enterprise context from the future detailed implementation scope.

**Acceptance:** the group accepted this work on 19 October 2026, confirmed by Omar. The P01-P09 inventory, responsibilities, relationships and enterprise boundaries are accepted. See [business analysis](https://github.com/OmarFrouh/DaESD-Group-40/blob/main/docs/business-analysis.md).

**Completion criteria:** process/responsibility inventory and short abstraction explanation; all four can use it to check the strategic BPMN for gaps. [B p3]

### S1-03 - Construct the strategic BPMN draft

**Owners:** all four; Omar coordinates editing and publication. **Review:** Allel coordinates; each member checks another section. **Status:** In Progress - model jointly developed; group walkthrough and peer review pending. **Priority/size:** P0/L. **Depends on:** S1-02 and current stakeholder findings.

- [x] Jointly develop the editable strategic BPMN draft; Omar handles editing and publication.
- [x] Represent P01-P09, enterprise responsibilities, actors and external interactions in the strategic draft.
- [ ] Walk through its business meaning; resolve obvious notation/readability problems.
- [x] Save the editable BPMN with its diagram layout and a meaningful description of this version.

**Development responsibilities:** Omar - enterprise overview, participants/responsibilities, catalogue and browsing (P01-P02); Riyad - ordering, payments, commission and settlements (P03-P05); Isam - quality incidents, investigation, containment, traceability, communication and resolution (P06); Hakim - food miles, surplus offers, waste reduction and community content (P07-P09).

**Progress:** all four developed the original model; Omar edited and published it as organiser in [commit 287e6c6](https://github.com/OmarFrouh/DaESD-Group-40/commit/287e6c6). The 24 October revision separates the proposed UC3 activities, clarifies escalation and further-action routes, restores the 20-mile scope and tidies the layout. See the [BPMN](../models/strategic.bpmn) and [model notes](strategic-model.md). It covers P01-P09 and is non-executable. The business walkthrough and peer review remain pending; no group or tutor approval of the revision is recorded.

**Completion criteria:** the model covers the enterprise processes, responsibilities and external interactions. Each member can explain their section and its connections. Review is tracked in S1-07. [B pp3,5,14]

### S1-04 - Record the chosen UC3 and prepare its scope rationale

**Owner:** Isam coordinates; all four decide. **Reviewer:** Omar. **Priority/size:** P0/M. **Depends on:** shared reading of C and U; S1-01/S1-02 initial findings.

- [ ] Read U p3 together and check all required outcomes against the coverage table above.
- [ ] Add the rationale for our recorded UC3 choice to the shared `docs/functional-scope.md`, alongside the A/B definitions.
- [ ] Identify what remains uncertain about F-A/F-B, supporting test data/services and workload; prepare those points for tutor agreement.

**Completion criteria:** the existing recorded choice is supported by a source-grounded rationale in `docs/functional-scope.md`. **Use Case 3 was selected on 19 October and is recorded in the repository; the written rationale is still to do. Dr Khoa's A/B approval is in the decision notes.** [B pp3-4; U p3]

### S1-05 - Define candidate functionality A

**Owner:** Isam. **Reviewer:** Hakim and Omar. **Priority/size:** P0/M. **Depends on:** S1-04, enterprise context.

- [ ] State outcome, trigger/end, participants, data, business rules and exclusions.
- [ ] Identify user tasks, automated work, decisions, services and exception paths.
- [ ] Define observable acceptance conditions and the relationship to F-B.
- [ ] Label assumptions and questions for the tutor; map the candidate into strategic context.
- [ ] For UC3 F-A, preserve incident creation, product/producer/affected-order lookup, producer investigation, no-risk and escalation outcomes, and appropriate suspension. Resolve the boundary and closure responsibility with F-B and record unresolved scope decisions for tutor approval.

**Completion criteria:** Isam's A section in the shared `docs/functional-scope.md` covers the trigger, outcome, actors, data, rules, alternatives, exceptions, acceptance conditions and connection to B. This defines scope; it does not require an executable operational model in Sprint 1. [B pp4-5]

### S1-06 - Define candidate functionality B

**Owner:** Hakim. **Reviewer:** Isam and Omar. **Priority/size:** P0/M. **Depends on:** S1-04; coordinate S1-05.

- [ ] Produce the same scope/acceptance detail for F-B.
- [ ] Check overlap, omitted business outcomes and shared data/responsibility with F-A.
- [ ] Explain why the pair together is appropriate for the selected use-case proposal.
- [ ] For UC3 F-B, preserve affected-customer identification, notification, each result, failed-contact follow-up and authorised closure or further action. Agree the incoming incident data and responsibility when further action is requested.

**Completion criteria:** Hakim's B section in the same `docs/functional-scope.md` defines its outcome, boundaries, data, alternatives and acceptance conditions, with an agreed A/B connection. The A/B split is approved; simulations and detailed operational policies still need agreement. [B pp4-5]

### S1-07 - Review and improve strategic coherence

**Owner:** Riyad (Allel) coordinates the shared strategic review and review notes; each member resolves feedback on their section and Omar coordinates model editing/publication. **Reviewer:** Isam and Hakim also check source fidelity and scope. **Priority/size:** P0/M. **Depends on:** S1-03, S1-05/06 when available.

- [ ] Review whole-enterprise coverage, responsibilities, external interfaces and abstraction.
- [ ] Check stakeholder/rule alignment and where the candidate functionalities belong.
- [ ] Record the reviewed version, actual attendees, findings, decisions and action owners in `docs/meeting-notes.md`.
- [ ] Make agreed corrections and have the reviewer verify the result.

**Completion criteria:** reviewed strategic model, actual review notes with verified corrections, and a list of open questions. The notes are our chosen evidence format, not a separate report required by the brief. [B p14]

### S1-08 - Agree the Sprint 1 plan and backlog priorities

**Owner:** Omar coordinates; all own their items. **Reviewer:** Allel. **Priority/size:** P0/M. **Depends on:** R-03 and current scope/analysis.

- [x] Establish the full 52-task product backlog, including later modelling, automation, integration, LESP, demonstrations and submission; published on 23 October in [commit c58839d](https://github.com/OmarFrouh/DaESD-Group-40/commit/c58839d94d34758e5df43189a9b4cf73e67dd781).
- [x] Link selected-use-case requirements to planned tasks and acceptance checks in the coverage table.
- [x] Prepare a draft [Sprint 1 plan](sprint-1-plan.md) with the agreed owners, proposed goal, work order, dependencies and review checks.
- [x] Commit and push `omar/sprint-1-plan`; open [PR #15](https://github.com/OmarFrouh/DaESD-Group-40/pull/15), linked to [S1-08 issue #12](https://github.com/OmarFrouh/DaESD-Group-40/issues/12), and request Riyad's review.
- [ ] Riyad reviews the latest PR version; resolve feedback and recheck corrections.
- [x] Record the goal confirmed by Omar on 24 October: finish model review, define A/B and prepare Sprint 1 evidence.
- [x] Record the 24-hour review window, Monday 26 October review and Thursday 29 October Sprint 1 submission.
- [ ] Record individual working capacity and exact session/cut-off times; the 24-hour turnaround is a review deadline.
- [ ] Order selected work by dependencies, rubric significance and risk; allocate review time and record blockers.
- [ ] Save the agreed current plan in `docs/sprint-1-plan.md` and reconcile priorities and estimates with this backlog and the board.

**Completion criteria:** the existing product backlog supports a feasible agreed Sprint 1 plan, with clear owners and estimates reflecting actual remaining time. The goal and review window are recorded; Riyad's review, capacity checks, exact times and final planning checks remain pending. S1-08 remains in progress. [B pp5,14]

### S1-09 - Obtain tutor guidance and record decisions

**Owner:** Omar coordinates questions; all attend/contribute where available. **Reviewer:** Allel. **Priority/size:** P0/S preparation plus session. **Depends on:** current evidence, including incomplete drafts and identified blockers.

- [ ] Take the analysis, strategic model, scope proposal and backlog to the practical.
- [x] Record Dr Khoa's A/B approval from 19 October, reported by Omar on 24 October.
- [ ] Confirm simulations, detailed policies, exact review/cut-off times, submission method, notation/runtime and matrix instructions.
- [x] Record the tutor decision and planning arrangements in `docs/meeting-notes.md`.
- [ ] Add further tutor answers and walkthrough findings, then have a teammate check the notes.
- [ ] Create owned follow-up issues. If scope is not yet approved, keep the implementation dependency blocked.

**Completion criteria:** dated tutor-feedback/decision record with next actions in `docs/meeting-notes.md`, with the resulting scope and access decisions reflected in the relevant project files. S2-01 records confirmed scope before detailed implementation. [B pp4,7]

### S1-10 - Prepare and perform the Sprint 1 review

**Owner:** all four; Allel coordinates navigation. **Reviewer:** each other. **Priority/size:** P0/M plus assessed session. **Depends on:** S1-01-08, current tutor feedback and repository access.

- [ ] Check the strategic model, business analysis, shared functionality scope, backlog, sprint plan, README/access, meeting/review evidence and contribution records; resolve gaps or record limitations.
- [ ] Rehearse the strategic sections: Omar overview/P01-P02, Riyad P03-P05, Isam P06, Hakim P07-P09. Link each to needs, the candidate scope and planned work.
- [ ] Each member explains their contribution and answers questions from the group.
- [ ] Record the assessed baseline/access and attend the confirmed review; capture actual feedback and owned actions in `docs/meeting-notes.md` afterwards.

**Completion criteria:** Sprint 1 review attended, files and contributions presented, and feedback added to the backlog. [B pp5-7,14]

## S2 - socio-technical and operational models with initial automation

### S2-01 - Resolve Sprint 1 feedback and secure implementation scope

**Owner:** Omar coordinates; relevant owners fix their artefacts. **Reviewer:** Allel. **Priority/size:** P0/M. **Depends on:** S1-09 and any S1 review feedback received.

- [x] Record the agreed A/B split: Dr Khoa, 19 October, reported by Omar on 24 October.
- [ ] Complete the written scope, resolve detailed policies and obtain agreement for proposed simulations.
- [ ] Record the approval, boundaries, outstanding assumptions and relevant feedback.
- [ ] Update scope cards, backlog and strategic model where needed; prioritise S1 corrections.

**Completion criteria:** explicit agreed scope before detailed implementation. A/B approval is recorded; analysis and review continue while simulations and detailed policies are resolved. [B p4]

### S2-02 - Construct and review SD

**Owner:** Omar. **Reviewer:** Allel. **Priority/size:** P0/L. **Depends on:** stakeholder register; confirmed notation/tool.

- [ ] Establish consistent actors and dependencies from the group's analysis.
- [ ] Model who relies on whom and for what using the taught notation and appropriate types.
- [ ] Explain expectations, responsibilities and consequences; check source/assumption grounding.
- [ ] Review, correct and save editable models that can be opened and read.

**Completion criteria:** SD shows the agreed actors, dependencies and rationale, with source references and peer review. [B pp3,15]

### S2-03 - Construct and review SR

**Owner:** Allel. **Reviewer:** Omar plus both flow leads. **Priority/size:** P0/L. **Depends on:** SD actor/dependency baseline; stakeholder reasoning.

- [ ] Develop actor rationale using goals, quality concerns, tasks/resources and justified relationships under the taught dialect.
- [ ] Include relevant tensions, competing goals and expectations from the case study and agreed scope.
- [ ] Check consistency with SD and implications for process requirements; correct after review.

**Completion criteria:** SR provides coherent reasons for choices and connects to SD/strategic/operational work. [B pp3,15]

### S2-04 - Review socio-technical implications and traceability

**Owner:** Omar with Allel contributing. **Reviewer:** Isam and Hakim. **Priority/size:** P1/M. **Depends on:** current SD/SR and process drafts.

- [ ] Ask each flow owner to identify the stakeholder goals and tensions affecting their process.
- [ ] Resolve inconsistent names, unsupported rationale or missing concerns.
- [ ] Add goal/model references to the shared traceability register and record remaining questions.

**Completion criteria:** the traceability record links stakeholder goals to process and implementation decisions. [B pp3,8,15]

### S2-05 - Construct operational BPMN F-A

**Owner:** Isam. **Reviewer:** Hakim; Omar checks requirements. **Priority/size:** P0/L. **Depends on:** agreed F-A scope; strategic/stakeholder baseline.

- [ ] Define complete trigger-to-outcome behaviour.
- [ ] Construct the operational model with appropriate participants, tasks, decisions, messages, events and subprocess structure.
- [ ] Cover required alternatives, failures and external interactions; identify data and service needs.
- [ ] Walk routes, review notation/boundaries and save the editable BPMN file with a legible diagram layout.

**Completion criteria:** complete, substantial and traceable F-A model; relevant routes and outcomes are explainable. [B pp4,15]

### S2-06 - Construct operational BPMN F-B

**Owner:** Hakim. **Reviewer:** Isam; Omar checks requirements. **Priority/size:** P0/L. **Depends on:** agreed F-B scope; strategic/stakeholder baseline.

- [ ] Perform the equivalent modelling, data/service identification and route checks for F-B.
- [ ] Review shared assumptions/interfaces with F-A and correct mismatched responsibilities or field meanings.

**Completion criteria:** F-B meets the same standard as F-A; the pair is coherent. The handoff follows the agreed business sequence. [B pp4,15]

### S2-07 - Agree the five-model baseline and traceability

**Owner:** Allel coordinates model consistency; all model leads update. **Reviewer:** Omar. **Priority/size:** P0/M. **Depends on:** S2-02-06 drafts.

- [ ] Follow selected requirements across source, SD/SR, strategic and operational views.
- [ ] Resolve naming, boundary, responsibility and rule conflicts; record why changes were made.
- [ ] Retain the agreed editable models with legible layouts and source references.

**Completion criteria:** a member can navigate the chain in both directions; five models describe the same business. [B pp4,8,15]

### S2-08 - Establish executable environment and shared contracts

**Owner:** Allel. **Reviewer:** Isam and Hakim. **Priority/size:** P0/M/L depending on access. **Depends on:** scope agreement for project implementation; module runtime guidance.

- [ ] Confirm version, deployment access, supported service integration and safe local configuration.
- [ ] Define shared data identifiers/types, variable conventions, component ownership and service input/output/error contracts from the approved models.
- [ ] Identify each member's code/process work, including named components for Omar and Allel.
- [ ] Verify the taught execution mechanism, document setup and distinguish component checks from complete process execution.

**Completion criteria:** another member can use the environment; contracts are specific enough for flow and service owners to implement independently. Secrets stay out of source history. [B pp4,6-7]

### S2-09 - Implement the traceability component

**Owner:** Omar. **Reviewer:** Allel and consuming flow lead. **Priority/size:** P0/L; refine after selection. **Depends on:** S2-01, S2-08.

- [ ] Confirm the traceability component's responsibility and the tasks that use it.
- [ ] Agree the product, producer, affected-order and customer lookup contract in S2-08.
- [ ] Define input/output types, business rules and expected success/rejection/error results.
- [ ] Implement it using the taught/approved stack and check meaningful valid/invalid cases.
- [ ] Provide the checked component, interface and setup notes to the workflow owner. Integrated runs are checked in S2-12 or S2-13.

**Completion criteria:** working component with documented inputs, outputs, business rules and passing interface checks. Full workflow integration is checked separately in S2-12/S2-13. [B pp4-6]

### S2-10 - Implement notification integration

**Owner:** Allel. **Reviewer:** Omar and consuming flow lead. **Priority/size:** P0/L; refine after selection. **Depends on:** S2-01, S2-08.

- [ ] Confirm the notification integration responsibility and interface.
- [ ] Start from the proposed UC3 notification integration/simulator: controllable success/failure responses and recorded per-recipient outcomes. Confirm the permitted simulation boundary with the tutor and agree the contract in S2-08.
- [ ] Implement the agreed service integration, including data exchange and success/failure responses.
- [ ] Check the interface and provide the component to the workflow owner. Verify process integration in S2-12/S2-13.

**Completion criteria:** notification integration passes its interface checks and is ready for workflow integration in S2-12/S2-13. [B pp4-6,15]

### S2-11 - Make F-A user interaction and data executable

**Owner:** Isam. **Reviewer:** Omar. **Priority/size:** P0/L. **Depends on:** S2-05, S2-08 and scope approval.

- [ ] Configure executable BPMN, meaningful user tasks and Camunda Forms.
- [ ] Define field/variable types, required values, inputs/outputs and relevant decision expressions.
- [ ] Deploy the process, complete user tasks and check data and branching.
- [ ] Export BPMN/Forms and document how to reproduce this partial execution.

**Completion criteria:** deployed F-A user tasks and Forms pass the data and branching checks. [B pp4-6,15]

### S2-12 - Add F-A initial services and integrated execution

**Owner:** Isam; service owners support. **Reviewer:** Hakim. **Priority/size:** P0/L. **Depends on:** S2-11 and required service contracts/components.

- [ ] Wire appropriate service tasks and remaining initial business logic.
- [ ] Run a meaningful initial path through user work, automated work, decisions and data.
- [ ] Record observed output and unfinished S3 behaviour.

**Completion criteria:** substantial initial executable functionality for F-A, including suitable services; configured service tasks are handled by running workers or the agreed integration mechanism. [B pp5-6,15]

### S2-13 - Make F-B initial execution work with Forms and services

**Owner:** Hakim; service owners support. **Reviewer:** Allel and Isam. **Priority/size:** P0/L; split into Forms/data and integration issues. **Depends on:** S2-06, S2-08 and required components.

- [ ] Configure F-B Forms/user tasks, variables, branches and executable BPMN.
- [ ] Implement/wire suitable initial service tasks and business logic.
- [ ] Run an integrated scenario and check the data and result.
- [ ] Export artefacts, record evidence and identify remaining S3 work.

**Completion criteria:** F-B runs an initial integrated scenario with Forms, decisions and services by the Sprint 2 review. [B pp5-6,15]

### S2-14 - Review execution evidence and update the S3 backlog

**Owner:** Omar coordinates the execution-evidence/defect register and backlog; all test/review, including Hakim's technical scenario work. **Reviewer:** Allel. **Priority/size:** P0/M. **Depends on:** current S2 implementations.

- [ ] Check the initial routes and relevant data/service contracts with another member operating them.
- [ ] Record actual outcomes, unresolved defects and model-to-runtime differences.
- [ ] Update traceability and prioritise complete alternatives/errors/integration work for S3.

**Completion criteria:** execution evidence, known limitations and prioritised remaining work. [B pp6,15]

### S2-15 - Prepare and perform the Sprint 2 review

**Owner:** all four; Omar coordinates model narrative. **Reviewer:** each other. **Priority/size:** P0/M plus assessed session. **Depends on:** S2 stage gate and accessible baseline.

- [ ] Rehearse the five-model relationship and initial execution of both functionalities.
- [ ] Check each person can explain choices, variables, service boundaries and their own contribution.
- [ ] Attend the confirmed review; record baseline, feedback and owned follow-up tasks.

**Completion criteria:** Sprint 2 demonstration covers stakeholder models, operational models, initial execution and team progress. [B pp6-7,15]

## S3 - complete, integrate, evaluate and demonstrate

### S3-01 - Turn Sprint 2 feedback into the final sprint plan

**Owner:** Omar coordinates; all estimate. **Reviewer:** Allel. **Priority/size:** P0/M. **Depends on:** feedback and current scenario/defect register.

- [ ] Classify missing required behaviour, correctness defects, explanation gaps and optional polish.
- [ ] Prioritise risky interfaces/error paths early; allocate owners, review time and capacity.
- [ ] Confirm demonstration/submission appointments and the realistic completion sequence.

**Completion criteria:** agreed Sprint 3 plan covering completion of both functionalities. [B pp6,16]

### S3-02 - Complete F-A behaviour

**Owner:** Isam. **Reviewer:** Omar. **Priority/size:** P0/L. **Depends on:** F-A initial execution and approved requirements.

- [ ] Implement the remaining successful-route work and all relevant approved alternatives/exceptions.
- [ ] Integrate Forms/data/decisions/services across the complete workflow.
- [ ] Run every F-A requirement scenario; record observed outcomes and resolve blockers.
- [ ] Update operational BPMN, code, Forms, source links and run instructions consistently.

**Completion criteria:** F-A completes the approved end-to-end functionality and appropriate failures, with repeatable evidence. [B pp4,6,16]

### S3-03 - Complete F-B behaviour

**Owner:** Hakim. **Reviewer:** Allel. **Priority/size:** P0/L. **Depends on:** F-B initial execution and approved requirements.

- [ ] Perform equivalent completion, integration, scenario checking and documentation for F-B.
- [ ] Resolve shared-data/interface problems with F-A and component owners.

**Completion criteria:** F-B meets the same complete execution standard as F-A. [B pp4,6,16]

### S3-04 - Complete and test traceability

**Owner:** Omar. **Reviewer:** Allel and consumer. **Priority/size:** P0/M/L. **Depends on:** S2-09 and final process requirements.

- [ ] Complete agreed business/error cases and necessary data checks.
- [ ] Run meaningful component tests and integration scenarios in the consuming workflow.
- [ ] Document component behaviour, test results, limitations and source acknowledgements.

**Completion criteria:** traceability component passes workflow scenarios, including agreed failure cases. [B pp6,9,16]

### S3-05 - Complete and test notification integration

**Owner:** Allel. **Reviewer:** Omar and consumer. **Priority/size:** P0/M/L. **Depends on:** S2-10 and final process requirements.

- [ ] Complete the remaining integration/error behaviour and shared data exchange.
- [ ] Test suitable service unavailability/rejection/recovery cases and inspect outcomes.
- [ ] Document interface assumptions, setup and meaningful limitations.

**Completion criteria:** robust, explainable integration with verified process-state changes. [B pp6,16]

### S3-06 - Check the combined system and failure handling

**Owner:** Allel coordinates; all fix their components. **Reviewer:** Omar. **Priority/size:** P0/L. **Depends on:** S3-02-05.

- [ ] Exercise both workflows with the shared/supporting components and consistent identifiers/data.
- [ ] Verify component boundaries and agreed interactions; avoid unnecessary coupling.
- [ ] Check realistic technical failure handling and any consequential duplicate/retry risk in the chosen design.
- [ ] Correct mismatches and repeat affected integrated scenarios.

**Completion criteria:** coherent service/interface/process integration with observed data and failure results. [B pp6,16]

### S3-07 - Review Forms and user interaction

**Owner:** Isam for F-A, Hakim for F-B. **Reviewer:** the other flow lead plus Omar. **Priority/size:** P1/M each. **Depends on:** working Forms.

- [ ] Try realistic user inputs, missing/invalid values, labels, required fields and role/task assignment.
- [ ] Check the user sees information needed for the business decision and useful correction feedback.
- [ ] Verify submitted values actually affect the expected process logic/data; fix issues.

**Completion criteria:** effective usable Forms integrated with the workflow; evaluation reflects the case's stakeholders. [B p16]

### S3-08 - Review contracts, data and setup reproducibility

**Owner:** Allel. **Reviewer:** Hakim on a fresh/independent setup where available. **Priority/size:** P0/M/L. **Depends on:** integrated implementation.

- [ ] Check documented inputs/outputs, types, identifiers, errors, component ownership and configuration against actual code/processes.
- [ ] Follow the README from a known starting state and run a representative scenario for both workflows.
- [ ] Fix missing steps, dependencies, unsafe defaults and misleading instructions.

**Completion criteria:** a second member can run the artefacts without undocumented personal knowledge. [B pp7,16]

### S3-09 - Perform independent scenario checks and resolve defects

**Owner:** Hakim cross-tests F-A; Isam cross-tests F-B. Omar checks F-A requirements and Allel F-B integration, with independent checks assigned according to component authorship. **Reviewer:** relevant author fixes and a different member retests. **Priority/size:** P0/L. **Depends on:** runnable flows.

- [ ] Use scenario IDs with source, input, expected output, actual result, version and evidence.
- [ ] Identify who implemented the behaviour being checked; assign another member to its independent check. Independent checks are assigned to someone who did not implement the behaviour being tested.
- [ ] Cover success, relevant alternatives/errors, invalid inputs, external failures and case-specific boundaries.
- [ ] Open reproducible defect items; retest fixes and affected integrated routes.

**Completion criteria:** recorded test results, resolved defects and a list of remaining issues. [B p16]

### S3-10 - Final five-model and implementation consistency audit

**Owner:** Omar. **Reviewer:** Allel; each model lead corrects their own work. **Priority/size:** P0/M. **Depends on:** final behaviour and current models.

- [ ] Follow representative critical requirements from source/goal through all relevant model levels into Forms/services/scenarios.
- [ ] Inspect implemented behaviour for an untraced requirement or an obsolete model claim.
- [ ] Resolve inconsistencies, update the saved models and record remaining deliberate limitations.

**Completion criteria:** clear end-to-end traceability and a coherent final baseline. [B pp6,8,16]

### S3-11 - Evaluate relevant LESP implications

**Owner:** Omar coordinates; every member supplies design examples. **Reviewer:** Hakim. **Priority/size:** P0/M/L. **Depends on:** design decisions and relevant source research.

- [ ] Select legal, ethical, social and professional issues relevant to the chosen workflows/data/stakeholders.
- [ ] Consult current official/primary sources as appropriate; distinguish evidence from assumptions.
- [ ] Explain the affected goal/process, design response, tradeoff and residual limitation.
- [ ] Link each major claim to a model/implementation decision and prepare to discuss it; use UWE Harvard where references are included.

**Completion criteria:** LESP evaluation links current sources to design decisions, tradeoffs and remaining limitations. [B pp1,6,16]

### S3-12 - Preserve Task 2 integration readiness

**Owner:** Allel. **Reviewer:** all component owners. **Priority/size:** P0/M. **Depends on:** implementation/contracts and consistency check.

- [ ] Identify retained processes, Forms, services, models and their extension/integration points.
- [ ] Document current simulated components, dependencies, data contracts and known limitations.
- [ ] Explain the credible next integration work while detailed Task 2 requirements remain pending.

**Completion criteria:** both functionalities have documented interfaces, setup and remaining work for Task 2. [B pp3-6,16]

### S3-13 - Review evidence and complete the contribution matrix

**Owner:** Omar coordinates; everyone reviews/signs their own agreement. **Reviewer:** all four. **Priority/size:** P0/M. **Depends on:** ongoing G-04 evidence; tutor's matrix guidance.

- [ ] Collect each member's modelling, code, integration, testing, review and project work records.
- [ ] Agree contribution percentages from the work records; complete required member/component/overall fields as instructed, checking totals and consistency.
- [ ] Include group/tutor/date; member IDs/names/roles; applicable component and overall totals of 100%; required individual justifications; discussion date/duration/attendance, disagreement/resolution and verification checklist. Confirm handling of unused member and Task 2 rows.
- [ ] Resolve contribution disagreements and seek tutor guidance where needed before signing.
- [ ] Each member signs and dates the agreed matrix; save it in the repository.

**Completion criteria:** signed matrix matches the contribution records, agreed percentages and required template fields. [B pp7,11-13; M]

### S3-14 - Prepare the live demonstration runbook and Q&A

**Owner:** Allel coordinates; each member writes their own speaking notes. **Reviewer:** Omar. **Priority/size:** P0/M. **Depends on:** confirmed time allowance and runnable implementation.

- [ ] Plan an enterprise-to-execution explanation with both functionalities and appropriate alternatives/errors.
- [ ] Specify test data, start/reset steps, expected outcomes, operator/speaker and evidence to inspect.
- [ ] Include integration, model consistency, LESP and Task 2 readiness; distribute participation meaningfully.
- [ ] Prepare answers about model choices, data, services, exceptions, integration and each member's contribution.

**Completion criteria:** runbook matches the implemented system and confirmed demonstration format. A slide deck or recording is not a required deliverable. [B p6]

### S3-15 - Rehearse with all four and fix the gaps

**Owner:** all four; Omar records actions. **Reviewer:** each other. **Priority/size:** P0/M. **Depends on:** S3-14 and current execution.

- [ ] Run the demonstration in the allowed time, with running processes and services.
- [ ] Ask individuals to justify both their own choices and the broader system.
- [ ] Record failures/confusion, fix them and recheck affected behaviour or explanation.

**Completion criteria:** every member can participate confidently and accurately; known limitations are stated. [B pp6,16]

### S3-16 - Prepare the assessed Sprint 3 baseline and attend its review

**Owner:** all four; Allel coordinates access/version. **Reviewer:** all four. **Priority/size:** P0/M plus assessed session. **Depends on:** Sprint 3 completion checks and confirmed appointment.

- [ ] Check all required artefacts, evidence and access before the confirmed review cut-off.
- [ ] Record the baseline and demonstrate live at the confirmed appointment; collect feedback.
- [ ] If the live appointment is after repository submission, preserve the submitted baseline and coordinate the later appointment through F-03.

**Completion criteria:** Sprint 3 review attended and feedback recorded. The repository submission deadline remains separate. [B pp2,6-7]

## F - repository submission and later appointment, if any

### F-01 - Audit the submission package

**Owner:** Omar coordinates. **Reviewer:** Allel and Hakim; all check owned artefacts. **Priority/size:** P0/M. **Depends on:** current S3 artefacts and matrix.

- [ ] Check all five models, executable BPMN, Forms, source code, setup instructions, project records, repository history, references and signed contribution matrix.
- [ ] Check final claims against the tested version, and remove accidental credentials/private or real financial data.
- [ ] Verify assessor access using the confirmed procedure and record any remaining blocker.

**Completion criteria:** complete, coherent, accessible repository baseline ready before the final cut-off. [B pp2,6-7]

### F-02 - Complete the formal repository submission

**Owner:** Allel coordinates; all confirm readiness. **Reviewer:** Hakim. **Priority/size:** P0/S. **Depends on:** F-01 and confirmed submission instructions.

- [ ] Complete the module team's specified repository/link/version submission steps well before **14:00 UK time, 10 December 2026**.
- [ ] Record the submitted baseline commit and any required receipt/confirmation.
- [ ] Check the submitted destination/version and continued assessor access.

**Completion criteria:** submission receipt or confirmation, submitted commit and assessor access recorded. No 48-hour late window. [B p2]

### F-03 - Preserve the baseline and attend any remaining demonstration

**Owner:** all four; Allel coordinates appointment/access. **Reviewer:** Hakim. **Priority/size:** P0/appointment-dependent. **Depends on:** schedule clarification and submitted baseline.

- [ ] Confirm whether the January final-review entry creates a remaining appointment.
- [ ] Retain access, runtime instructions and the submitted version; rehearse that version if a later demo is required.
- [ ] Attend the confirmed appointment and retain feedback; distinguish future Task 2 work from the Task 1 baseline.

**Completion criteria:** all confirmed review appointments attended and the Task 1 version retained for Task 2. [B pp2,6; S]

## G - recurring work throughout every sprint

We track these tasks throughout each sprint, with dated entries on the board or meeting log.

### G-01 - Maintain backlog, capacity and blockers

**Owner:** Omar coordinates; each person updates their items. **Reviewer:** Allel. **Priority:** P0.

- [ ] Before each sprint, agree goal, capacity, priorities, dependencies and review time.
- [ ] During work, update status using evidence; give every blocker a next action/owner.
- [ ] After tutor review, turn feedback into issues and revise the plan without losing formal requirements.

**Completion criteria:** board status, artefacts and reported progress agree. [B pp5-7]

### G-02 - Review work and improve collaboration

**Owner:** rotating meeting facilitator; all contribute. **Reviewer:** another member. **Priority:** P0.

- [ ] Review model, code and process changes regularly.
- [ ] Record decisions, changes requested and resolutions; conduct a short retrospective after reviews.
- [ ] Raise group-working problems early; keep records of attempts to contact an unresponsive member and contact the module team promptly when needed.

**Completion criteria:** feedback improves the project and responsibility is explicit. [B p7]

### G-03 - Prepare and deliver individual assessed stand-ups

**Owner:** each person. **Reviewer:** optional peer rehearsal. **Priority:** P0.

- [ ] Prepare completed work/evidence, next step, blocker/resolution and connection to the sprint goal.
- [ ] Attend the scheduled practical and explain their work and answer questions using their own understanding.
- [ ] Record feedback and required actions; verify missed-session/support arrangements with the tutor.

**Completion criteria:** stand-up attended, work explained and feedback recorded. Nine scheduled stand-ups; best six scores count. [B pp13,18]

### G-04 - Keep traceability, authorship and contributions current

**Owner:** each artefact author; Omar coordinates traceability and evidence. **Reviewer:** relevant peer. **Priority:** P0.

- [ ] Link changes to requirements, decisions or tasks and retain the related files and commits.
- [ ] Update affected models, contracts, scenarios and setup when a design changes.
- [ ] Record individual and shared contributions, references and required acknowledgements.
- [ ] Review workload and adjust future assignments while retaining completed contribution records.

**Completion criteria:** repository history, artefacts, project records and individual explanations tell a consistent story. [B pp7-9,11-13]

## Quick ownership index

| Person | Primary owned tasks; all also share recurring/review/submission responsibilities |
|---|---|
| **Omar** | R-01, R-03 and R-04 coordination; R-02 repository setup/invitations completed; S1-01-02, S1-03 shared development and publication, S1-08-09; S2-01-02, S2-04, S2-09, S2-14 coordination; S3-01, S3-04, S3-10-11, S3-13, S3-15 actions; F-01; G-01/G-04 coordination; strategic overview/P01-P02, SD, lookup, traceability, LESP and F-A requirement checks |
| **Allel** | R-02 follow-up review; S1-01 support, S1-03 strategic P03-P05, S1-07 review; S2-03, S2-04 support, S2-07-08, S2-10; S3-05-06, S3-08, S3-12, S3-14; F-02/F-03 coordination; SR, notification integration, shared setup and handover |
| **Isam** | S1-03 strategic P06; S1-04-05; S2-05, S2-11-12; S3-02 and F-A Forms/code; F-B cross-review/testing; F-A live explanation |
| **Hakim** | S1-03 strategic P07-P09; S1-06; S2-06, S2-13; S2-14 technical scenarios/testing; S3-03 and F-B Forms/code; F-A cross-review/testing; own contribution evidence and matrix agreement; F-01 peer review |

We review workload using task complexity, learning time and availability. Each member is responsible for their stand-ups, contribution records and agreement to the final matrix.
