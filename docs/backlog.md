# Group 40 product backlog

Updated 25 October 2026. Use Case 3: Food Quality Incident and Customer Traceability.

This is the full Task 1 backlog. The [Sprint 1 board](https://github.com/users/OmarFrouh/projects/3/views/1) tracks 14 foundation/Sprint 1 tasks: **7 Done, 7 In Progress, 0 Todo**. Later tasks remain here until their sprint is planned.

## Scope and responsibilities

The strategic BPMN was developed jointly. Omar edited and published it. Sections: Omar overview/P01-P02; Riyad P03-P05; Isam P06; Hakim P07-P09.

Omar coordinates planning and records; Riyad maintains requirements and coordinates review; Isam owns rationale/A; Hakim owns B. Later models remain Omar SD, Riyad SR, Isam operational A and Hakim operational B.

Dr Khoa approved the broad A/B split on 19 October. A and B are written, reviewed and merged in [PR #24](https://github.com/OmarFrouh/DaESD-Group-40/pull/24) and [PR #25](https://github.com/OmarFrouh/DaESD-Group-40/pull/25). A covers FR1-FR8; B covers FR9-FR14; both support ER9. Simulations and detailed operational policies remain open. See [scope](functional-scope.md) and [decisions](meeting-notes.md).

## Sprint 1 status

| Tasks | Position |
|---|---|
| R-01, R-03, S1-01, S1-02 | Complete: agreement, board setup, analysis and inventory |
| S1-04, S1-05, S1-06 | Complete: rationale/A and B, including peer reviews |
| S1-03, S1-07 | Diagram and combined review complete; walkthrough findings and records/correction verification remain |
| S1-08 | [PR #15](https://github.com/OmarFrouh/DaESD-Group-40/pull/15) reviewed and merged; final planning/availability checks remain |
| R-04 | Work evidence recorded; personal confirmations and contribution-entry peer checks remain |
| R-02, S1-09 | Broad split approved; marker access, presentation arrangement and remaining tutor answers open |
| S1-10 | Preparation underway; rehearsal, assessed review and feedback remain |

## Remaining work by owner

- **Riyad:** verify the records/corrections and complete walkthrough findings on #11; help confirm access and presentation arrangements.
- **Omar:** consolidate records, keep the plan/backlog consistent, coordinate contribution checks, confirm assessment arrangements and record tutor answers.
- **Isam:** address final A/P06 findings, explain P06, confirm contributions and peer-check evidence.
- **Hakim:** address final B/P07-P09 findings, explain P07-P09, confirm contributions and peer-check evidence.
- **All four:** agree remaining availability and rehearsal time, complete the walkthrough record, rehearse and attend the chosen review format.

Monday 26 October: practical/Standup 3. Blackboard ZIP deadline: 14:00 UK, Thursday 29 October; in-class groups submit before presenting. Format/tutor arrangement and marker access remain open. [Instructions](https://blackboard.uwe.ac.uk/ultra/courses/_385767_1/announcements/announcement-detail?courseId=_385767_1&announcementId=_1431660_1&view=announcement). SD/SR, operational models and runtime tests are later sprint work.

**Signed matrix:** still outstanding. The [6 October announcement](https://blackboard.uwe.ac.uk/ultra/courses/_385767_1/announcements/announcement-detail?courseId=_385767_1&announcementId=_1427725_1&view=announcement) permits adapting the supplied template to this project. Actual percentages, justifications, discussion details and signatures require group agreement. No separate Sprint 1 matrix deadline is established in the announcements.

## Tracking work

Each task has an owner, reviewer, dependencies and completion criteria. We link files, commits and review results in the corresponding issue. We mark work Done after the completion checks and review. We update priorities after tutor feedback and agree estimates against our available time.

**Priority:** P0 = needed for an assessed deliverable; P1 = supporting quality or risk work. **Provisional size:** S = 15-45 minutes; M = 45-120 minutes; L = several sessions. Owners will revise these estimates during sprint planning.

**Review dates:** Monday 26 October practical/Standup 3. Choose in-class review with the tutors or a maximum 10-minute MP4. Submit the Blackboard ZIP before presenting in class, and by 14:00 UK on 29 October in all cases. Full submission-point instructions and marker access still need checking. Sprint 2 review week begins 16 November; Sprint 3 review week begins 7 December, with later appointments unconfirmed. The final repository deadline is **before 14:00 UK time on 10 December 2026**, with no 48-hour late window.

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

**Status:** Complete. **Priority/size:** P0/S. [Task R-01](https://github.com/OmarFrouh/DaESD-Group-40/issues/1).

Reviewer: All four
Depends on: None
Estimate: S (provisional). Priority: High.

- [x] Record roles, WhatsApp, practical availability and attendance commitments.
- [x] Publish the agreement and link its commit.

[Agreement](https://github.com/OmarFrouh/DaESD-Group-40/blob/main/docs/team-agreement.md) | [Publication](https://github.com/OmarFrouh/DaESD-Group-40/commit/363674af3b7113c1b3074df9265eda328cdcb45b)

### R-02 - Verify and establish the shared repository

**Status:** In Progress. **Priority/size:** P0/M. [Task R-02](https://github.com/OmarFrouh/DaESD-Group-40/issues/2).

Owner: Omar. Access/submission follow-up: Riyad.

- [x] Create the repository, invite the team and add the README.
- [x] Confirm all four members have repository access.
- [ ] Confirm lecturer access to the repository and required evidence.
- [x] Establish the Blackboard ZIP deadline and method from the 22 October announcement.
- [ ] Check the full submission point, selected format and marker access; prepare and submit the correct package.

Record confirmed answers under #13 in [docs/meeting-notes.md](https://github.com/OmarFrouh/DaESD-Group-40/blob/main/docs/meeting-notes.md). Team access is complete; marker access and submission preparation remain open.

### R-03 - Set up the shared task board

**Status:** Complete. **Priority/size:** P0/M. [Task R-03](https://github.com/OmarFrouh/DaESD-Group-40/issues/3).

Reviewer: Allel
Depends on: #1
Estimate: M (provisional). Priority: High.

- [x] Create Todo, In progress and Done columns.
- [x] Add foundation and Sprint 1 tasks with assignees and completion checks.
- [x] Give all four members board access and link it from the README.
- [x] Record how to track blockers, reviews and evidence.

Keep later sprint tasks in the term plan until needed.

[Board](https://github.com/users/OmarFrouh/projects/3/views/1) | [README update](https://github.com/OmarFrouh/DaESD-Group-40/commit/7a7c12f418ada9bbb563e067a21c4be7e36c2def)

14 tasks added and assigned. Omar has admin access; Allel, Isam and Hakim have write access. Board rules are recorded in the README. The sprint goal is agreed; remaining availability and records checks are tracked under S1-08.

### R-04 - Record individual contributions

**Status:** In Progress. **Priority/size:** P0/S per member. [Task R-04](https://github.com/OmarFrouh/DaESD-Group-40/issues/4).

Omar maintains the shared record. Each member confirms their entries; another member checks the evidence.

- [x] Publish the initial contribution record with setup, analysis and model entries.
- [x] Publish planning, scope and review evidence in the PRs below.
- [x] Prepare the latest completed work and review links in the contribution record for teammate checking.
- [ ] Each member confirms their actual entries.
- [ ] Another member records their name, check date and any corrections.

Evidence: Omar’s planning [PR #15](https://github.com/OmarFrouh/DaESD-Group-40/pull/15) and model corrections [PR #23](https://github.com/OmarFrouh/DaESD-Group-40/pull/23); Isam’s A [PR #16](https://github.com/OmarFrouh/DaESD-Group-40/pull/16), [PR #18](https://github.com/OmarFrouh/DaESD-Group-40/pull/18), [PR #24](https://github.com/OmarFrouh/DaESD-Group-40/pull/24); Hakim’s B/coordination [PR #17](https://github.com/OmarFrouh/DaESD-Group-40/pull/17), [PR #19](https://github.com/OmarFrouh/DaESD-Group-40/pull/19), [PR #22](https://github.com/OmarFrouh/DaESD-Group-40/pull/22), [PR #25](https://github.com/OmarFrouh/DaESD-Group-40/pull/25). Riyad approved #15, #22 and #23; Hakim approved #24; Isam approved #25.

The local [contribution record](contributions.md) includes the completed work and review links and awaits teammate checking and publication. PR reviews verify the named deliverables; each member still confirms their contribution entries.

## S1 - strategic analysis, candidate scope and planning

### S1-01 - Establish the stakeholder and business-rule register

**Status:** Complete. **Priority/size:** P0/M initially, then refine. [Task S1-01](https://github.com/OmarFrouh/DaESD-Group-40/issues/5).

Reviewer: Isam and Hakim
Depends on: None
Estimate: M (provisional). Priority: High.

Omar: stakeholders, needs and dependencies. Riyad (Allel): requirements and business rules.

- [x] Draft source-referenced stakeholder needs, responsibilities and dependencies.
- [x] Add Riyad's 14 UC3 requirements, 14 enterprise requirements and 11 business rules, incorporating wording and source-reference corrections.
- [x] Separate source facts, interpretations and open questions, including no-risk closure authority.
- [x] Consolidated requirements and stakeholder analysis accepted by the group, as confirmed by Omar on 19 October 2026.
- [x] Group acceptance recorded; remaining scope and authority questions retained for clarification.

[Combined analysis](https://github.com/OmarFrouh/DaESD-Group-40/blob/main/docs/business-analysis.md). Requirements commit: [d023257](https://github.com/OmarFrouh/DaESD-Group-40/commit/d0232577f3b3a463009e29aae64028823ab0d9de). Complete. Group acceptance confirmed by Omar on 19 October 2026.

Final accepted version: [65ef2d4](https://github.com/OmarFrouh/DaESD-Group-40/commit/65ef2d44c477a6847271869ae91927150d511c7e). Dr Khoa approved the broad A/B split on 19 October; see the [Tutor decision](https://github.com/OmarFrouh/DaESD-Group-40/blob/main/docs/meeting-notes.md#19-october-2026-tutor-agreement). Detailed operational policies and proposed simulations remain open under #13.

### S1-02 - Identify enterprise processes and responsibilities

**Status:** Complete. **Priority/size:** P0/M. [Task S1-02](https://github.com/OmarFrouh/DaESD-Group-40/issues/6).

Reviewer: Riyad (Allel)
Depends on: #5
Estimate: M (provisional). Priority: High.

- [x] List nine major enterprise activities with their outcomes and responsibilities.
- [x] Identify relationships, information exchanges and external interactions.
- [x] Explain the strategic level and distinguish the enterprise from the proposed UC3 implementation scope.
- [x] Group accepted the inventory, responsibilities and strategic boundaries, as confirmed by Omar on 19 October 2026.

[Enterprise process inventory](https://github.com/OmarFrouh/DaESD-Group-40/blob/main/docs/business-analysis.md#enterprise-processes-and-responsibilities), commit [dddc1d5](https://github.com/OmarFrouh/DaESD-Group-40/commit/dddc1d5aeafb0cb4d3202992f08426c682cd6de8). Complete. Group acceptance confirmed by Omar on 19 October 2026. Supports the strategic BPMN task #7.

Final accepted version: [65ef2d4](https://github.com/OmarFrouh/DaESD-Group-40/commit/65ef2d44c477a6847271869ae91927150d511c7e). Dr Khoa approved the broad A/B split on 19 October; see the [Tutor decision](https://github.com/OmarFrouh/DaESD-Group-40/blob/main/docs/meeting-notes.md#19-october-2026-tutor-agreement). Detailed operational policies and proposed simulations remain open under #13.

### S1-03 - Construct the strategic BPMN draft

**Status:** In Progress. **Priority/size:** P0/L. [Task S1-03](https://github.com/OmarFrouh/DaESD-Group-40/issues/7).

Contributors: Omar, Riyad, Isam and Hakim. Editing/publication: Omar. Review coordinator: Riyad.

- [x] Model enterprise activities, responsibilities and external interactions.
- [x] Save the native BPMN and check schema, import and readability.
- [x] Publish the UC3/layout revision in [066473b](https://github.com/OmarFrouh/DaESD-Group-40/commit/066473bc9468982068a0deb0d663b3437525d939).
- [x] Correct approval wording and model notes through [PR #23](https://github.com/OmarFrouh/DaESD-Group-40/pull/23), approved by Riyad and merged.
- [x] Record Riyad’s combined check of `e2fe253` on #11.
- [ ] Consolidate detailed findings and verification for the walkthrough reported on 25 October.
- [ ] Resolve and verify any remaining final-review findings.

[models/strategic.bpmn](https://github.com/OmarFrouh/DaESD-Group-40/blob/main/models/strategic.bpmn) | [docs/strategic-model.md](https://github.com/OmarFrouh/DaESD-Group-40/blob/main/docs/strategic-model.md)

Sections: Omar overview/P01-P02; Riyad P03-P05; Isam P06; Hakim P07-P09. The broad A/B split is approved. Detailed policies and proposed simulations remain open. The diagram is prepared; this task stays open for walkthrough findings and final verification.

### S1-04 - Record the chosen UC3 and prepare its scope rationale

**Status:** Complete. **Priority/size:** P0/M. [Task S1-04](https://github.com/OmarFrouh/DaESD-Group-40/issues/8).

Owner: Isam. Peer review: Hakim.

- [x] Select UC3 and record the choice.
- [x] Write a source-backed rationale.
- [x] Explain the business outcomes and two substantial functionalities.
- [x] Record unresolved operational and simulation questions for #13.
- [x] Complete peer review and merge the rationale/A correction.

Evidence: initial scope [PR #16](https://github.com/OmarFrouh/DaESD-Group-40/pull/16); final rationale/A [PR #24](https://github.com/OmarFrouh/DaESD-Group-40/pull/24), approved by Hakim and merged on 25 October. [docs/functional-scope.md](https://github.com/OmarFrouh/DaESD-Group-40/blob/main/docs/functional-scope.md) contains the rationale and source references.

The broad split was approved by Dr Khoa. Simulations and detailed policies remain open under #13. Final combined model/scope review is tracked separately in #11.

### S1-05 - Define candidate functionality A

**Status:** Complete. **Priority/size:** P0/M. [Task S1-05](https://github.com/OmarFrouh/DaESD-Group-40/issues/9).

Owner: Isam. Peer review: Hakim.

- [x] Define A’s outcome, trigger, participants, information and exclusions.
- [x] Cover reporting, product/producer/order lookup, evidence, investigation, no-risk closure, escalation and appropriate suspension.
- [x] Permit possible customer impact to pass to B before confirmation.
- [x] Define acceptance conditions and the A/B handover.
- [x] Preserve incident history, results and outstanding review on returns.
- [x] Map FR1-FR8 and supporting ER9; retain sources and open operational questions.
- [x] Complete peer review and merge the final A correction.

Evidence: [PR #16](https://github.com/OmarFrouh/DaESD-Group-40/pull/16), [PR #18](https://github.com/OmarFrouh/DaESD-Group-40/pull/18) and [PR #24](https://github.com/OmarFrouh/DaESD-Group-40/pull/24). Hakim approved #24 before merge. Coordination is recorded in [PR #22](https://github.com/OmarFrouh/DaESD-Group-40/pull/22) and [Isam’s confirmation](https://github.com/OmarFrouh/DaESD-Group-40/pull/22#issuecomment-6400993565).

Output: A in [docs/functional-scope.md](https://github.com/OmarFrouh/DaESD-Group-40/blob/main/docs/functional-scope.md). This completes the Sprint 1 written scope. Operational BPMN and execution are Sprint 2 work; combined review recorded on #11; records verification remains open.

### S1-06 - Define candidate functionality B

**Status:** Complete. **Priority/size:** P0/M. [Task S1-06](https://github.com/OmarFrouh/DaESD-Group-40/issues/10).

Owner: Hakim. Peer review: Isam.

- [x] Define B’s outcome, trigger, participants, information and exclusions.
- [x] Cover affected-customer traceability, notifications and individual results.
- [x] Cover failed-contact alternatives/manual follow-up and authorised review.
- [x] Distinguish closure, further investigation in A and further communication in B.
- [x] Preserve incident history, successful results and outstanding review across returns.
- [x] Agree coordination with Isam; map FR9-FR14 and supporting ER9; retain open policies.
- [x] Complete peer review and merge the final B correction.

Evidence: [PR #17](https://github.com/OmarFrouh/DaESD-Group-40/pull/17), [PR #19](https://github.com/OmarFrouh/DaESD-Group-40/pull/19), [PR #22](https://github.com/OmarFrouh/DaESD-Group-40/pull/22) and [PR #25](https://github.com/OmarFrouh/DaESD-Group-40/pull/25). Isam approved #25 before merge; his coordination agreement is [Isam’s confirmation](https://github.com/OmarFrouh/DaESD-Group-40/pull/22#issuecomment-6400993565).

Output: B in [docs/functional-scope.md](https://github.com/OmarFrouh/DaESD-Group-40/blob/main/docs/functional-scope.md). This completes the Sprint 1 written scope. Operational BPMN and execution are Sprint 2 work; combined review recorded on #11; records verification remains open.

### S1-07 - Review and improve strategic coherence

**Status:** In Progress. **Priority/size:** P0/M. [Task S1-07](https://github.com/OmarFrouh/DaESD-Group-40/issues/11).

Coordinator: Riyad. The walkthrough was reported on 25 October with all four. Omar consolidates the shared records; detailed findings and verification remain open.

- [x] Record the model/scope cross-check and text corrections in [PR #23](https://github.com/OmarFrouh/DaESD-Group-40/pull/23); Riyad approved the correction before merge.
- [x] Resolve sequential A/B coordination in [PR #22](https://github.com/OmarFrouh/DaESD-Group-40/pull/22) and obtain [Isam’s confirmation](https://github.com/OmarFrouh/DaESD-Group-40/pull/22#issuecomment-6400993565).
- [x] Complete peer review of final A ([PR #24](https://github.com/OmarFrouh/DaESD-Group-40/pull/24), Hakim) and B ([PR #25](https://github.com/OmarFrouh/DaESD-Group-40/pull/25), Isam).
- [x] Riyad records the combined check of `e2fe253` with no substantive mismatch: [review](https://github.com/OmarFrouh/DaESD-Group-40/issues/11#issuecomment-6401984028).
- [x] Riyad reports a walkthrough on 25 October with all four members.
- [ ] Complete its detailed findings and correction-verification record.
- [ ] Owners resolve remaining findings; another member verifies each correction against the revised version.
- [x] Prepare the consolidated review and decisions in [meeting notes](meeting-notes.md).
- [ ] A teammate verifies the records revision before it is published.

Riyad reviewed: [e2fe253](https://github.com/OmarFrouh/DaESD-Group-40/commit/e2fe253ced3c6a91d2e19b41401d6f5c68b00e24). Main now includes approval-record updates #26/#27 at `501c34f`; those later changes were outside his reviewed commit.

Final checks: P01-P09 coverage and responsibilities; requirement/source alignment; A FR1-FR8 and B FR9-FR14; P06 handover, no-risk closure, failed contact, authorised review and further-action routes.

Sections: Omar overview/P01-P02; Riyad P03-P05; Isam P06; Hakim P07-P09. The combined check is recorded on #11. The walkthrough was reported as held; its detailed findings and correction verification remain open. This records batch preserves #26/#27 and still needs teammate verification before publication.

### S1-08 - Agree the Sprint 1 plan and backlog priorities

**Status:** In Progress. **Priority/size:** P0/M. [Task S1-08](https://github.com/OmarFrouh/DaESD-Group-40/issues/12).

Owner: Omar; all four agree remaining work and availability. Reviewer: Riyad.

- [x] Publish the product backlog and requirement coverage.
- [x] Record the Sprint 1 goal, owners, work order, dependencies and checks.
- [x] Riyad approves the latest planning changes in [PR #15](https://github.com/OmarFrouh/DaESD-Group-40/pull/15).
- [x] Merge the reviewed planning work to main.
- [ ] Confirm remaining availability and rehearsal time with the group.
- [x] Reconcile the local README, sprint plan and backlog with completed work and remaining actions; teammate verification and publication remain.
- [ ] Verify the records and board agree after the final review update.

Evidence: [PR #15](https://github.com/OmarFrouh/DaESD-Group-40/pull/15) is approved and merged. [docs/sprint-1-plan.md](https://github.com/OmarFrouh/DaESD-Group-40/blob/main/docs/sprint-1-plan.md) | [docs/backlog.md](https://github.com/OmarFrouh/DaESD-Group-40/blob/main/docs/backlog.md)

The goal and 24-hour review window are agreed. Scope corrections and approval records are merged through #24-27. The local records are reconciled; this task remains open for teammate verification, remaining availability and presentation arrangements.

### S1-09 - Obtain tutor guidance and record decisions

**Status:** In Progress. **Priority/size:** P0/S preparation plus session. [Task S1-09](https://github.com/OmarFrouh/DaESD-Group-40/issues/13).

Owner: Omar. Reviewer/follow-up: Riyad.

- [x] Discuss the broad A/B split with Dr Khoa on 19 October.
- [x] Record that approval, reported by Omar on 24 October, in the [Tutor decision](https://github.com/OmarFrouh/DaESD-Group-40/blob/main/docs/meeting-notes.md#19-october-2026-tutor-agreement).
- [x] Publish written A/B definitions and coordination through #22, #24 and #25.
- [ ] Confirm seeded historical orders and simulated notifications before relying on them in implementation.
- [x] Establish submission instructions from the 22 October announcement.
- [ ] Confirm presentation choice/tutor arrangement and marker access; check the full Blackboard submission point under #2.
- [ ] Record new tutor answers, dates and owned follow-ups in the meeting notes.

The Blackboard ZIP is due by 14:00 UK on 29 October, and before an in-class presentation. The group must arrange the in-class option with tutors or submit a maximum 10-minute MP4. Presentation arrangement and marker access remain open. Broad functionality approval is complete; detailed permissions, early no-risk closure and other operational policies remain open for later design.

### S1-10 - Prepare and perform the Sprint 1 review

**Status:** In Progress. **Priority/size:** P0/M plus assessed session. [Task S1-10](https://github.com/OmarFrouh/DaESD-Group-40/issues/14).

Owners: all four. Navigation: Riyad. Shared records: Omar.

- [x] Prepare the analysis, native strategic BPMN, written A/B scope and sprint plan in the repository.
- [x] Riyad completes the combined review on #11.
- [ ] Finish walkthrough findings, records/correction verification and contribution checks.
- [ ] Verify final links, model opening, assessed version and lecturer access under #2.
- [ ] Rehearse each person’s section and individual contribution update.
- [ ] Agree presentation format and tutor arrangement; record the review time.
- [ ] Prepare the links document and correct Blackboard ZIP; submit before presenting in class or by the video deadline.
- [ ] Attend the assessed review and record actual feedback and owned follow-ups.

Evidence: planning [PR #15](https://github.com/OmarFrouh/DaESD-Group-40/pull/15), model corrections [PR #23](https://github.com/OmarFrouh/DaESD-Group-40/pull/23), A [PR #24](https://github.com/OmarFrouh/DaESD-Group-40/pull/24)/#26, B [PR #25](https://github.com/OmarFrouh/DaESD-Group-40/pull/25)/#27, and [Riyad’s combined check](https://github.com/OmarFrouh/DaESD-Group-40/issues/11#issuecomment-6401984028). Presentation attendance and feedback remain open.

Sections: Omar overview/P01-P02; Riyad P03-P05; Isam P06; Hakim P07-P09. Each member explains their contribution and the wider model. Blackboard ZIP deadline: 14:00 UK on 29 October; in-class groups submit before presenting. Format/access follow-up is tracked in #2/#13. Close after the actual review and feedback record.

## S2 - socio-technical and operational models with initial automation

### S2-01 - Resolve Sprint 1 feedback and secure implementation scope

**Owner:** Omar coordinates; relevant owners fix their artefacts. **Reviewer:** Allel. **Priority/size:** P0/M. **Depends on:** S1-09 and any S1 review feedback received.

- [x] Record the agreed A/B split: Dr Khoa, 19 October, reported by Omar on 24 October.
- [x] Complete and peer-review the written rationale/A/B scope.
- [ ] Resolve detailed operational policies and obtain agreement for proposed simulations.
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
- [ ] Agree contribution percentages from the work records; complete required member/component/overall fields using the supplied template adapted to Task 1, checking totals and consistency.
- [ ] Include group/tutor/date; member IDs/names/roles; applicable component and overall totals of 100%; required individual justifications; discussion date/duration/attendance, disagreement/resolution and verification checklist. Adapt the template’s criteria to Task 1 under the 6 October announcement; do not fill future work as completed.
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
