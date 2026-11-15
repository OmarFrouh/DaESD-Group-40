# DaESD Group 40

Distributed and Enterprise Software Development, UWE, 2026-27.

We chose **Use Case 3: Food Quality Incident and Customer Traceability**. Our strategic BPMN covers the whole Bristol Regional Food Network. The two functionalities for detailed implementation are **A: investigation and product containment** and **B: affected-customer communication and resolution**.

## Team

| Member | Sprint 1 work | Sprint 2 work |
|---|---|---|
| Omar | Stakeholders and process inventory, planning and records, BPMN overview/P01-P02, editing and publication | Operational A with Hakim, traceability lookup, review and planning |
| Riyad (Allel) | Requirements and business rules, combined review, BPMN P03-P05 | Strategic BPMN with Hakim, B workers, notification simulator and shared SQLite |
| Isam | UC3 rationale, A scope and coordination, BPMN P06 | SR, operational B model and Forms |
| Hakim | B scope and coordination, BPMN P07-P09 | SD, strategic BPMN with Riyad, operational A with Omar |

All four developed the Sprint 1 strategic BPMN together. Omar edited and published the shared file.

## Sprint progress

Sprint 1 rehearsal, submission and assessed review are complete. All 14 foundation/Sprint 1 tasks are Done.

The strategic model review is complete. Hakim’s SD and Isam’s SR are on `main` through [PR #35](https://github.com/OmarFrouh/DaESD-Group-40/pull/35) and [PR #36](https://github.com/OmarFrouh/DaESD-Group-40/pull/36). They agree on all five actors and 18 dependencies. The [Sprint 2 notes](docs/meeting-notes.md#local-sprint-2-integration-follow-up-15-november-2026) record the corrections and local integration.

A and B use one SQLite database and run together in Camunda 8. [PR #37](https://github.com/OmarFrouh/DaESD-Group-40/pull/37) merged the tested build. The [demo setup](demo/README.md) covers both workers and Forms. The [Monday plan](docs/meeting-notes.md#monday-demo-plan) records the speaking order and live case. The [requirements and checks](docs/operational-traceability.md) link the models to the implementation, results and open decisions. [Sprint 2 board](https://omarfrouh.atlassian.net/jira/software/projects/DESD40/boards/1)

[Strategic BPMN follow-up](https://omarfrouh.atlassian.net/browse/DESD40-19) | [SD](https://omarfrouh.atlassian.net/browse/DESD40-20) | [SR](https://omarfrouh.atlassian.net/browse/DESD40-21) | [Jira backlog](https://omarfrouh.atlassian.net/jira/software/projects/DESD40/boards/1/backlog)

## Project files

- [Business analysis](docs/business-analysis.md): stakeholders, requirements, rules and process inventory.
- [Strategic BPMN](models/strategic.bpmn) and [model notes](docs/strategic-model.md) describe the enterprise and its process links. Open the BPMN in Camunda Modeler or another BPMN viewer.
- The [SD](models/strategic-sd.txt) and [dependency table](docs/strategic-dependencies.md) record actor dependencies and their links to the BPMN. The [SR](models/strategic-sr.txt) explains the actors’ goals and decisions. Open both model files in piStar.
- [Operational A](models/operational-a.bpmn) and [operational B](models/operational-b.bpmn) are the deployable BPMN files.
- [Functional scope](docs/functional-scope.md): agreed A/B boundaries, coordination and outstanding operational decisions.
- [Jira backlog](https://omarfrouh.atlassian.net/jira/software/projects/DESD40/boards/1/backlog): tasks, owners, priorities, completion checks and dependencies.
- [Sprint 1 historical record](https://omarfrouh.atlassian.net/issues/?jql=project%20%3D%20DESD40%20AND%20sprint%20%3D%203%20ORDER%20BY%20key%20ASC): completed foundation/Sprint 1 tasks and their evidence.
- [Team agreement](docs/team-agreement.md), [meeting notes](docs/meeting-notes.md) and [contributions](docs/contributions.md): working arrangements, decisions and work evidence.

## Sprint 1 submission record

Sprint 1 rehearsal, submission and assessed review are complete, confirmed by Omar on 2 November. No further repository-access action is needed.

The published Blackboard deadline was **14:00 UK, Thursday 29 October**, with in-class groups submitting before presenting. The original instructions are retained in the [meeting notes](docs/meeting-notes.md#sprint-1-submission-instructions).

## Working together

We coordinate through WhatsApp and track tasks and sprints in Jira. Each member updates their own tasks and links work and review evidence. GitHub holds project files, branches, commits and pull requests. We normally use task branches and teammate review, with one editor per shared file. Changes are published in batches, and decisions are recorded in the relevant project document.

Task statuses are To Do, In Progress and Done. We mark tasks Done after their completion checks and review. Blockers include a reason, owner and next action. Priorities and estimates are agreed during sprint planning. The former GitHub project board is retained only as historical evidence.
