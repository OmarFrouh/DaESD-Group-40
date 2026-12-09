# DaESD Group 40 — BRFN Use Case 3

UWE Bristol · UFCFTR-30-3 Distributed and Enterprise Software Development (2026–27) · Assessment Task 1.

We implemented **Use Case 3: Food Quality Incident and Customer Traceability** for the Bristol Regional Food Network (BRFN), decomposed into two executable Camunda 8 workflows sharing an append-only SQLite case store:
- **Functionality A (`BRFN_FunctionalityA` + `BRFN_ProducerReply`):** incident intake, product/producer/order traceability, producer evidence requests, 24-hour non-interrupting reporter progress updates, authorised containment (suspension or recorded no-suspension decision), and verified closure with reporter outcome.
- **Functionality B (`BRFN_FunctionalityB`):** affected-recipient grouping, targeted customer notifications via an idempotent journal, failed-contact follow-up, and authenticated authorised review with targeted rework loops.

## Quick start

Requires **Python 3.11+** and the **Camunda 8 Run 8.10.9** ZIP for your OS in `Downloads` (or set `BRFN_CAMUNDA_ARCHIVE`). From the repository root:

```sh
python3 brfn-system/start_demo.py          # macOS / Linux
py -3 brfn-system/start_demo.py            # Windows (or: python brfn-system/start_demo.py)
```

This unpacks Camunda 8.10.9, seeds SQLite, deploys all 3 BPMN models and 25 Forms, starts both Python workers, and opens Operate and Tasklist (sign in with `demo` / `demo`). Run the unit test suite with:

```sh
python3 brfn-system/run_demo.py test       # 108/108 passing (macOS & Windows)
```

See [brfn-system/README.md](brfn-system/README.md) for the full walkthrough, `--fresh` / `--status` / `--no-browser` options, manual Windows PowerShell setup, and B diagnostic probes.

## Repository contents

| Path | Contents |
| --- | --- |
| [models/](models/) | Strategic BPMN (`strategic.bpmn`), combined UC3 i* SD/SR (`strategic_sd-sr.txt`, plus superseded `strategic-sd.txt` / `strategic-sr.txt`), executable Operational A (`operational-a.bpmn`), Operational B (`operational-b.bpmn`), and supporting `producer-reply.bpmn`. |
| [brfn-system/](brfn-system/) | Cross-platform launcher (`start_demo.py`), runner (`run_demo.py`), Python workers for A (16 + 2 job types) and B (7 job types), 25 Camunda Forms, SQLite schema/migrations, runtime policies, and 108 unit tests. |
| [docs/Business-Analysis-and-Scope.pdf](docs/Business-Analysis-and-Scope.pdf) | Consolidated business analysis (stakeholders, FR1–FR14, ER1–ER14, BR1–BR11), strategic BPMN & i* alignment, A/B scope, Sprint 3 policy status, and 15/15 verified acceptance criteria. |
| [docs/LESP-Evaluation.pdf](docs/LESP-Evaluation.pdf) | Legal, ethical, social, and professional evaluation (MO2) with UWE Harvard references and system-design impact table. |
| [docs/Contribution-Matrix.pdf](docs/Contribution-Matrix.pdf) | Signed Sprint 1–3 contribution matrix (25% equal split, scaling factor 1.00, area breakdown and individual evidence). |
| [docs/operational-traceability.md](docs/operational-traceability.md) | Technical traceability from FR/SD/SR to BPMN and workers, `CallB` handover contract, and live Camunda 8.10.9 verification results (Windows & macOS). |
| [docs/task-2-readiness.md](docs/task-2-readiness.md) | Component interfaces, simulated-to-production replacement map, extension points, and Task 2 backlog designs. |

## Team and project management

Work is tracked in [Jira (`DESD40`)](https://omarfrouh.atlassian.net/jira/software/projects/DESD40/boards/1/backlog) across Sprints 1–3, using feature branches and peer-reviewed pull requests on GitHub.

| Member | GitHub | Core contributions (Sprints 1–3) |
| --- | --- | --- |
| Omar Al Frouh | `OmarFrouh` | Repository & Jira coordination; strategic BPMN P01–P02; Operational A pairing; Python worker migration & restart recovery; Sprint 3 Policies 1 (A), 2, 4 & 5; `brfn-system/` restructure, `BRFN_ProducerReply`, and cross-platform launcher. |
| Chouaib Hakim | `chouaibhakim76-ui` | Functionality B scope; strategic BPMN P07–P09 & revisions; i* SD model (`D01–D16`) & clean-up; Operational A reporter loop, white-box pools, explicit merges, tutor-feedback timer/groups & Windows launcher fixes; Task 2 readiness; Contribution Matrix. |
| Isam Sameer Isam Abukhalil | `Isam-AK` | Functionality A scope & UC3 rationale; strategic BPMN P06; i* SR & combined `strategic_sd-sr.txt` model; Operational B BPMN & 4 Forms; Sprint 3 B redesign (20→11 link events, recovery Form, customer pool, fingerprints). |
| Allel Riad (Riyad) Akhelal | `RiadUWE` | UC3 requirements (`FR1–FR14`, `ER1–ER14`) & business rules; strategic BPMN P03–P05 & revision; Sprint 2 B workers, shared SQLite schema & notification policy; Sprint 3 LESP evaluation, B check docs & independent Windows verification. |
