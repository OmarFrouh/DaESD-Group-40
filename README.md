# DaESD Group 40

Distributed and Enterprise Software Development, UWE, 2026-27.

**Use Case 3:** Food Quality Incident and Customer Traceability.

## Team

| Member | Responsibility |
| --- | --- |
| Omar | SD, project coordination and publication of the shared strategic BPMN |
| Allel | SR and shared technical setup |
| Isam | Operational BPMN A: investigation and product containment |
| Hakim | Operational BPMN B: customer communication and resolution |

The strategic BPMN was developed jointly by all four members. Omar handled editing and publication as organiser. The [section responsibilities](docs/strategic-model.md#development-responsibilities) record each member's contribution.

## Sprint 1

- [Sprint 1 task board](https://github.com/users/OmarFrouh/projects/3/views/1)
- [Sprint 1 plan](docs/sprint-1-plan.md): draft in [PR #15](https://github.com/OmarFrouh/DaESD-Group-40/pull/15), awaiting Riyad's review; goal agreed and reviews due within 24 hours. We still need individual hours and exact times. S1-08 is In Progress.
- [Team agreement (R-01)](docs/team-agreement.md): complete.
- [Contribution record (R-04)](docs/contributions.md): started; member confirmations and peer checks pending.
- [Business analysis (S1-01)](docs/business-analysis.md): complete; group acceptance confirmed on 19 October.
- [Enterprise processes (S1-02)](docs/business-analysis.md#enterprise-processes-and-responsibilities): complete; nine activities, responsibilities and relationships agreed on 19 October.
- Foundation and Sprint 1 tasks are assigned on the board. All four members have edit access.
- [Strategic BPMN (S1-03)](models/strategic.bpmn): prepared; peer review pending. The editable file opens in Camunda Web Modeler or a BPMN desktop modeler. Its coverage and decisions are recorded in the [model notes](docs/strategic-model.md).
- Next: finish the shared A/B scope document, review the strategic model and complete the remaining planning checks.
- Dr Khoa agreed the A/B split on 19 October, reported by Omar on 24 October. Simulated notifications and seeded orders still need agreement.
- Reviews are due by Sunday 25 October. The stand-up and assessed Sprint 1 review are Monday 26 October; Sprint 1 submission is Thursday 29 October. We still need the exact times and submission method. Lecturer access is not arranged. See the [decision notes](docs/meeting-notes.md).

## Working process

The [product backlog](docs/backlog.md) covers the full term. The Sprint 1 board tracks our current foundation and Sprint 1 tasks.

We use **Todo**, **In Progress** and **Done** on the board. A task is complete when its evidence is linked and its named reviewer has checked it. Blocked tasks carry the `blocked` label and a recorded next action. Estimates remain provisional until we agree capacity in S1-08.

We record decisions and tutor feedback in the relevant project document, and completed work in the [contribution record](docs/contributions.md). Omar publishes agreed changes in batches.

For new work, each member uses a task branch, such as `omar/sprint-1-plan`, and commits their own changes using their own Git account. We use short commit messages describing the change, then open a pull request for a teammate to review before merging into `main`. The task and contribution record link to the work and review.

Isam prepares the rationale/A scope first; Hakim drafts B alongside him and adds it to the current reviewed shared file. Riyad can start model/source checks now; the final scope alignment needs both definitions. Omar coordinates shared BPMN, README, backlog and contribution edits. Riyad records model review and Omar records tutor decisions in the same meeting-notes file at agreed times. We use one editor per shared file at a time and update task branches after relevant merges.

## Files

Project records are in `docs/`; editable diagrams are in `models/`. Implementation and tests will use `src/` and `tests/` when that work begins.
