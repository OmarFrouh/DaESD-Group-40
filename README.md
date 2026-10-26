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

Updated 26 October 2026. [Board](https://github.com/users/OmarFrouh/projects/3/views/1): **10 Done, 4 In Progress, 0 Todo**.

- [Business analysis and enterprise inventory](docs/business-analysis.md): accepted; S1-01/S1-02 complete.
- [Functional scope](docs/functional-scope.md): rationale, A and B reviewed and merged through [PR #24](https://github.com/OmarFrouh/DaESD-Group-40/pull/24) and [PR #25](https://github.com/OmarFrouh/DaESD-Group-40/pull/25); S1-04/05/06 complete.
- [Strategic BPMN](models/strategic.bpmn): complete for Sprint 1; approval wording corrected through [PR #23](https://github.com/OmarFrouh/DaESD-Group-40/pull/23). Open in Camunda Web Modeler or a BPMN modeler. [Model notes](docs/strategic-model.md) explain coverage and decisions.
- [Sprint plan](docs/sprint-1-plan.md): [PR #15](https://github.com/OmarFrouh/DaESD-Group-40/pull/15) approved and merged. Final planning and availability checks remain.
- [Team agreement](docs/team-agreement.md): complete. [Contributions](docs/contributions.md): entries accepted and all four named peer checks completed on 25 October; R-04 complete.
- Riyad’s [combined review](https://github.com/OmarFrouh/DaESD-Group-40/issues/11#issuecomment-6401984028) is recorded. The walkthrough found no additional issues and Riyad approved [records PR #28](https://github.com/OmarFrouh/DaESD-Group-40/pull/28), now merged. S1-03/S1-07 are complete. Remaining: matrix discussion details/signatures, final access/submission checks and rehearsal.

Dr Khoa approved the broad A/B split on 19 October. Simulations and detailed policies remain open. Monday 26 October is the practical/Standup 3. The [22 October instructions](https://blackboard.uwe.ac.uk/ultra/courses/_385767_1/announcements/announcement-detail?courseId=_385767_1&announcementId=_1431660_1&view=announcement) require a Blackboard ZIP by **14:00 UK, Thursday 29 October**, or **before presenting** for in-class groups. The default without an in-class arrangement is a maximum 10-minute MP4. Omar confirmed the Monday 26 October in-class arrangement on 25 October. The exact slot and marker access still need checking. See [meeting notes](docs/meeting-notes.md).

The ZIP needs a document with repository/board links and any slides/code snippets used; video groups add the MP4. All four introduce themselves with full name and student ID. In-class attendance is physical. A local copy of the supplied contribution matrix is prepared; the agreed figures are recorded; actual discussion details and signatures remain outstanding. See [submission instructions and matrix](docs/meeting-notes.md#sprint-1-submission-instructions).

## Working process

The [product backlog](docs/backlog.md) covers the full term. The Sprint 1 board tracks our current foundation and Sprint 1 tasks.

We use **Todo**, **In Progress** and **Done** on the board. A task is complete when its evidence is linked and its named reviewer has checked it. Blocked tasks carry the `blocked` label and a recorded next action. Estimates remain provisional until we agree capacity in S1-08.

We record decisions and tutor feedback in the relevant project document, and completed work in the [contribution record](docs/contributions.md). Omar publishes agreed changes in batches.

For new work, each member uses a task branch, such as `omar/sprint-1-plan`, and commits their own changes using their own Git account. We use short commit messages describing the change, then open a pull request for a teammate to review before merging into `main`. The task and contribution record link to the work and review.

A and B are now merged. Riyad’s combined review is on issue #11. Riyad approved the shared records in PR #28. All four contribution-entry checks are recorded on issue #4. Each owner resolves findings on their section. Shared files have one editor at a time, and new branches start from current main.

## Files

Project records are in `docs/`; editable diagrams are in `models/`. Implementation and tests will use `src/` and `tests/` when that work begins.
