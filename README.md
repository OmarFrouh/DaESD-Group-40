# DaESD Group 40

Distributed and Enterprise Software Development, UWE, 2026-27.

We chose **Use Case 3: Food Quality Incident and Customer Traceability**. Our strategic BPMN covers the whole Bristol Regional Food Network. The two functionalities for detailed implementation are **A: investigation and product containment** and **B: affected-customer communication and resolution**.

## Team

| Member | Sprint 1 work | Sprint 2 work |
|---|---|---|
| Omar | Stakeholders and process inventory, planning and records, BPMN overview/P01-P02, editing and publication | Strategic BPMN revision and operational A with Hakim, traceability lookup, review and planning |
| Riyad (Allel) | Requirements and business rules, combined review, BPMN P03-P05 | Earlier strategic BPMN revision with Hakim, B workers, notification simulator and shared SQLite |
| Isam | UC3 rationale, A scope and coordination, BPMN P06 | SR, operational B model and Forms |
| Hakim | B scope and coordination, BPMN P07-P09 | SD, earlier strategic BPMN revision with Riyad, latest strategic BPMN and operational A with Omar |

All four developed the Sprint 1 strategic BPMN together. Omar edited and published the shared file.

## Sprint progress

Sprint 1 rehearsal, submission and assessed review are complete. All 14 foundation/Sprint 1 tasks are Done.

Omar and Hakim revised the strategic BPMN together for [PR #39](https://github.com/OmarFrouh/DaESD-Group-40/pull/39), and Omar reviewed it. [Hakim’s SD revision](https://github.com/OmarFrouh/DaESD-Group-40/commit/479412f0d5e7c71feb4595690c51b5d57802b893) and [Isam’s SR revision](https://github.com/OmarFrouh/DaESD-Group-40/pull/38) cover UC3 and agree on eight actors and 16 dependencies.

A and B share a SQLite database and use Python workers. The forms and workers are in [brfn-system/a](brfn-system/a) and [brfn-system/b](brfn-system/b), with shared setup in [brfn-system](brfn-system). [PR #37](https://github.com/OmarFrouh/DaESD-Group-40/pull/37) records the joint Camunda 8 test on 15 November. Run `python3 brfn-system/start_demo.py` (or `python brfn-system/start_demo.py` / `py -3 brfn-system/start_demo.py` on Windows) from the repository root to start Camunda, deploy the models and forms, and run both workers; when A is waiting for a producer reply, start **BRFN Producer Evidence Reply** directly in Camunda Tasklist. [PR #42](https://github.com/OmarFrouh/DaESD-Group-40/pull/42) records the Python migration and the launcher setup. The [system setup guide](brfn-system/README.md) covers prerequisites and the manual setup. The [operational traceability notes](docs/operational-traceability.md) link the current models to the workflows and record the earlier test results.

[Strategic BPMN follow-up](https://omarfrouh.atlassian.net/browse/DESD40-19) | [SD](https://omarfrouh.atlassian.net/browse/DESD40-20) | [SR](https://omarfrouh.atlassian.net/browse/DESD40-21) | [Jira backlog](https://omarfrouh.atlassian.net/jira/software/projects/DESD40/boards/1/backlog)

## Project files

- [Business analysis](docs/business-analysis.md): stakeholders, requirements, rules and process inventory.
- [Strategic BPMN](models/strategic.bpmn) and [model notes](docs/strategic-model.md) describe the enterprise and its process links. Open the BPMN in Camunda Modeler or another BPMN viewer.
- Open the [combined UC3 SD/SR](models/strategic_sd-sr.txt) in piStar. It opens in the rationale view. Collapse the A investigator and B coordinator to see the actor-level dependencies. [PR #41](https://github.com/OmarFrouh/DaESD-Group-40/pull/41) merged both views into one file. The [separate SD](models/strategic-sd.txt) and [SR](models/strategic-sr.txt) record the reviewed inputs to the combined model. The [earlier enterprise dependency table](docs/strategic-dependencies.md) is retained for reference.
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
