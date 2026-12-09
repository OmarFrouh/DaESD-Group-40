# Task 2 readiness

This document records which Task 1 components carry into the Task 2 product, the interfaces between them, what is simulated today and what replaces it, where the design is meant to be extended, and the two agreed policies that are deferred to the Task 2 backlog. It describes `main` at `dd08512`, including the A reporter loop, B's redesigned flow and recovery Form, Policies 1 (A side), 2, 4 and 5, the standalone `BRFN_ProducerReply` process, the 24-hour reporter progress update, lane-aligned candidate groups and due dates, and the cross-platform launcher (`brfn-system/start_demo.py`).

The two automated functionalities from Task 1 are designed to integrate into the final Task 2 enterprise product. Because the Task 2 specification has not yet been released, section 3 records the group's planned replacements for the simulated Task 1 components.

## 1. What carries forward

| Artefact | Location | State at Task 1 submission | Role in Task 2 |
| --- | --- | --- | --- |
| i* SD/SR model | [`models/strategic_sd-sr.txt`](../models/strategic_sd-sr.txt) | Combined UC3 model, dependencies D01–D16 | Requirements baseline; new features cite the dependency they serve |
| Strategic BPMN | [`models/strategic.bpmn`](../models/strategic.bpmn) | UC3 shown as `Resolve` under P06 | Context for other marketplace processes |
| Operational and executable BPMN | [`models/operational-a.bpmn`](../models/operational-a.bpmn), [`models/operational-b.bpmn`](../models/operational-b.bpmn), [`models/producer-reply.bpmn`](../models/producer-reply.bpmn) | Two core UC3 processes (`BRFN_FunctionalityA`, `BRFN_FunctionalityB`), non-executable customer/producer pools, and a supporting producer-reply helper (`BRFN_ProducerReply`) | A and B deploy unchanged as the incident workflow; `BRFN_ProducerReply` is replaced by the Producer Portal API |
| Camunda Forms | `brfn-system/a/forms` (21, incl. `BRFN_ProducerReply`), `brfn-system/b/forms` (4) | 25 Forms bound by `formId`, deployed with the models | Kept as the staff task UI, or replaced by product screens that submit the same field keys |
| Job workers | `brfn-system/a/workers`, `brfn-system/b/workers` | 16 A, 7 B and 2 supporting producer-reply job types (section 2) | Become the incident service; each job type is a stable contract |
| Shared case store | [`brfn-system/database/schema.sql`](../brfn-system/database/schema.sql), [`a-schema.sql`](../brfn-system/database/a-schema.sql), [`migrations/`](../brfn-system/database/migrations/) | SQLite, STRICT tables, append-only triggers, revision counter | Schema and invariants move to the product database |
| Notification journal | [`migrations/002-notification-journal.sql`](../brfn-system/database/migrations/002-notification-journal.sql), `notification_adapter.py`, `notification_reconcile.py` | One operation per send, terminal outcome, reconcile tool | Kept in front of the real provider |
| Runtime policies | `brfn-system/runtime/*.json` | Reviewer allowlist, closure rules, simulation flags | Replaced by product configuration and roles |
| Checks | `brfn-system/run_demo.py test`, `brfn-system/b/workers/probe.py`, `brfn-system/scripts/verify_worker_restart.py` | 108 unit tests, 25 native B scenarios, joint A→B restart check; results in the [independent verification record](operational-traceability.md#sprint-3-independent-windows-verification-6-december-2026) | Regression suite for every Task 2 change to the workflow |

## 2. Components and interfaces

| Component | Provides | Requires | Contract |
| --- | --- | --- | --- |
| **A process** (`BRFN_FunctionalityA`) | Report intake, investigation, containment, closure, reporter reply | Report message or Form, B process, shared store | Starts on message `BRFN.QualityConcern` or the `RegisterReport` Form. Optional `relatedIncidentId` links a follow-up |
| **A→B call** (`CallB`) | Customer communication and authorised review for one incident | — | In: `incidentId`, `incidentRevision`, `handoverMode` (`communicationAndReview` or `reviewOnly`), `handover`. Out: `bResult` and `returnedRevision`. Parent and child variables are not propagated otherwise |
| **A workers** | `brfn-incident-open`, `brfn-product-lookup`, `brfn-producer-lookup`, `brfn-order-lookup`, `brfn-evidence-request-save`, `brfn-producer-request-send`, `brfn-evidence-response-save`, `brfn-evidence-gaps-save`, `brfn-incident-save-assessment`, `brfn-listing-suspend`, `brfn-incident-early-review-save`, `brfn-incident-load-return`, `brfn-incident-verify-b-outcome`, `brfn-followup-decision-save`, `brfn-reporter-outcome-send`, `brfn-reporter-progress-send` | Shared store, A tables, catalogue and order data | Each job checks the process owns the case, applies one change at the expected revision and records a worker receipt, so a retried job is idempotent |
| **B workers** | `brfn-b-load-incident`, `brfn-b-assess-communication`, `brfn-b-record-no-recipients`, `brfn-b-send-and-record`, `brfn-b-record-follow-up`, `brfn-b-assemble-review`, `brfn-b-save-review` | Shared store, notification adapter, reviewer evidence from Camunda | A failure returns a diagnostic and routes to *Resolve issue before retrying*. The case stays open |
| **A↔B through the shared store** | A's verification of B's outcome | B's saved records | Besides `CallB`, A reads B's rows directly: `brfn-incident-verify-b-outcome` and `brfn-incident-load-return` check the saved `reviewDecision`, `notificationResults`, `notificationAttempt`, `followUp` and `furtherWork` records. If A and B move behind separate service APIs in Task 2, these reads become an explicit query interface on B |
| **Shared case store** | `incidents`, `case_changes`, `case_records`, `case_record_links` | — | Every change names an owner (A or B) and the expected revision. A records `report`, `investigation`, `containment`, `lookup` and `evidence`. B records `notificationResults`, `notificationAttempt`, `followUp`, `reviewDecision` and `furtherWork` (`schema.sql:78-79`). Records and links are append-only |
| **Notification adapter** | Send with a terminal outcome per recipient | Provider (simulated) | `notification_operations` keeps one operation per send, so a retry refers to the original operation. Uncertain outcomes are reconciled before resending |
| **Reporter and producer messages** | Reporter outcome, 24-hour progress update, producer suspension notice, evidence request and reply (`brfn-producer-reply-load`, `brfn-producer-reply-publish`) | Delivery channel (simulated) | `a_outbound_messages` holds one row per purpose and subject (`reporterOutcome`, `reporterProgressUpdate`, `producerSuspensionNotice`). `producer_outbox` and `producer_inbox` carry evidence requests; `BRFN_ProducerReply` lets Tasklist submit a reply and publish `BRFN.ProducerEvidence` |
| **Identity and authority** | Who completed a task and whether they may decide | Camunda user-task audit | B reads the authenticated completers of `PrepareCommunication`, `FollowUpContact` and `AuthorisedReview` from the Camunda user-task audit, and checks the runtime reviewer allowlist for `AuthorisedReview`. A resolves the authenticated completer of `ApproveRestriction` the same way before checking `staff.can_suspend` |

## 3. Simulated today, and what replaces it

| Simulated in Task 1 | Where | Planned Task 2 replacement | What must stay true |
| --- | --- | --- | --- |
| Seeded producers, products, customers and orders | `seed.sql`, `a-seed.sql` | Catalogue and Order services of the marketplace product | A's lookups return the same `orderLinks` shape and lookup status (`matched`, `noMatches`, failed) |
| Notification provider | `notification_adapter.py` | A real email or SMS provider behind the same adapter | The journal and reconciliation still sit in front of the provider. Acceptance and evidence of contact stay separate |
| Reporter and producer delivery | `a_outbound_messages` (`channel = 'simulated'`), `models/producer-reply.bpmn`, `publish_demo_reply.py` | The same provider, plus a Producer Portal API / email route that replaces `BRFN_ProducerReply` | One message per purpose and subject. Verified destinations. No promotional content |
| One `demo` user and an allowlist | `brfn-system/runtime/review-*.json`, `staff` table | An identity provider with roles that match the lanes. Every user task already names its candidate group: `brfn-administrators`, `a-investigators`, `a-containment-approvers`, `authorised-reviewers`, `brfn-case-support`, `b-coordinators`, `local-producers` | Separation of duties: whoever records findings cannot approve closure |
| Local Camunda 8 Run and a SQLite file | `brfn-system/start_demo.py` (macOS, Windows, Linux), `brfn-system/run_demo.py`, `brfn-system/scripts/camunda-local.ps1` (Windows manual setup), `BRFN_DB_PATH` | Containerised deployment of Camunda, workers and a server database | STRICT constraints, append-only rules and the revision check are preserved in the new schema |

The [LESP evaluation](LESP-Evaluation.pdf) sets the legal and professional constraints on these replacements: batch-level traceability, personal-data minimisation and retention, service messages without promotion, role-based access and WCAG 2.2 checks.

## 4. Extension points

- **New reporter outcomes.** `send_reporter_outcome` maps the closing change to an outcome (`functionality_a.py:196`). Both current outcomes, `closedNoRiskInA` and `closedAfterCustomerCommunication`, use the same message purpose, `reporterOutcome`, with the outcome inside `body_json`. A new closure path adds one mapping there. The `purpose` check in `a-schema.sql:69` changes only for a new kind of message, as `producerSuspensionNotice` was.
- **New closure rules.** B's closure rules are named in `review_policy.py` and selected in `brfn-system/runtime/*.json`. Policy 2 uses this to accept an authorised decision not to suspend. Change both files together, because the policy tests read the runtime files.
- **New B record data.** Shared records are limited to five kinds per owner (`schema.sql:78-79`). New B data goes inside an existing kind, such as `notificationResults` with a new `assessmentType`, unless the schema and both workers change together.
- **New channels.** Add a channel behind the adapter. The *Prepare targeted message* submission has a fixed field set (`notification_workers.py:213`, `operator_completion.py:10`), so a channel choice should not add a submitted field to that Form.
- **Model and Form changes.** B's model and Forms are fingerprinted in `brfn-system/b/operational-sources.json`, and the Form and resource counts are fixed in `run_demo.py`, `probe_support.py` and `test_run_demo.py`. Any change updates them in the same commit.

## 5. Backlog: deferred policies

The group agreed five Sprint 3 policies ([Business Analysis and Scope](Business-Analysis-and-Scope.pdf), section 5). Policies 1 (A side), 2, 4 and 5 are implemented. These two are deferred, because each needs A and B to change together.

### 5.1 Policy 3: which orders count as affected

**Agreed rule.** Include delivered or collected orders even if later refunded or cancelled. Exclude orders that clearly never reached the customer. Review ambiguous orders manually.

**Current behaviour.**
- B stops with `eligibilityPolicyRequired` unless every linked order is `fulfilled` (`communication_workers.py:143-145`).
- A's closure check expects contact evidence for every order containing the product (`communication_recorded`, `functionality_a.py:755`; the per-order loop starts at `:791`).
- A accepts zero recipients only after a `noMatches` lookup, so "all orders excluded" cannot close.
- The order data has one free-text `fulfilment_status` and no separate payment state (`schema.sql:30-34`).

**Design.**
1. **Order data.** The Order service exposes delivery state (`delivered`, `collected`, `notDelivered`, `unknown`) separately from payment state (`paid`, `refunded`, `cancelled`). Classification: delivered or collected means included, whatever the payment state. Clearly not delivered means excluded. Anything else is ambiguous.
2. **B assessment.** *Check outstanding communication* classifies the orders instead of stopping. If any order is ambiguous, B routes to a new user task, *Decide order eligibility* (B coordinator). It shows the ambiguous orders read-only and records an include or exclude decision with a reason for each one.
3. **Storage.** There is no new record kind. The classification and decisions are saved as a `notificationResults` record with `assessmentType: "eligibility"`, listing included and excluded orders with reasons and the authenticated decider, and linked to the A lookup it is based on.
4. **A verification.** `communication_recorded` requires contact evidence only for included orders. It accepts an excluded order only when the latest eligibility record lists it with a reason and a decider. If every order is excluded, it treats the case like zero recipients.
5. **Model and Forms.** The new user task and its Form are added outside *Prepare targeted message*, so its fixed field set is kept. Fingerprints and counts are updated in the same PR.

**Tests that prove it.**
- Update `test_communication.py:141`, which asserts `eligibilityPolicyRequired` for non-fulfilled orders, in the same PR.
- B unit tests: delivered and refunded is included; not delivered is excluded; unknown is routed to the decision task; a decision without a reason is rejected.
- A unit tests: closure succeeds when excluded orders have a recorded decision, and fails without one; "all excluded" closes like zero recipients.
- A new `probe.py` scenario with its own fixture. The existing scenarios expect the seeded orders `ORD-01` to `ORD-03`, so they must stay unchanged.
- `verify_worker_restart.py` still passes.

### 5.2 Policy 1, B side: an escalated case later cleared to no risk

**Agreed rule.** An authorised reviewer may close in A when the evidence supports no risk and all required work is complete. A case already escalated to B needs B review. The A side is implemented: early closure in A now defaults to `reviewInA`.

**Current behaviour.** B blocks a cleared finding in three places:
- *Check outstanding communication* raises `clearedFindingPolicyRequired` when recipients exist (`communication_workers.py:387-391`);
- sending raises the same error (`notification_workers.py:248-252`);
- review adds the blocker "Cleared-finding closure policy is not agreed." (`review_evidence.py:45-46`).

`test_communication.py:142` asserts the block. On the A side, the concern key includes `riskFinding` (`functionality_a.py:778-780`), so a cleared finding produces a new key, and earlier warnings do not count towards closure.

**Design.**
1. **B assessment.** For a `noRisk` handover, B sends no new warning. If customers were already warned about this incident, B routes to *Prepare targeted message* with an all-clear update for exactly those customers. If nobody was warned, B goes straight to review.
2. **Closure rule.** A new rule in `review_policy.py` and the runtime JSON lets an authorised reviewer close a cleared case when either nobody was warned, or every previously warned customer has an update attempt under the cleared concern key.
3. **A verification.** For `noRisk`, `communication_recorded` checks update attempts for previously warned customers instead of warnings for every order.
4. **Reporter reply.** `send_reporter_outcome` gains an outcome such as `closedNoRiskAfterReview`.

**Tests that prove it.**
- Update `test_communication.py:142` in the same PR, since it currently asserts the block.
- B unit tests: cleared with no prior warning goes to review and closes; cleared with prior warnings requires the update before closure.
- A unit tests: closure is refused while an update is missing, and allowed once it is recorded.
- A `probe.py` review scenario for a cleared escalated case.
- `verify_worker_restart.py` still passes.

## 6. Order of work for Task 2

1. Replace the seeded data with the Catalogue and Order services behind A's lookup jobs, keeping the `orderLinks` contract. Then implement Policy 3, which depends on the new delivery and payment states.
2. Add identity and roles, then remove the runtime allowlist.
3. Connect the real provider behind the notification adapter, then implement Policy 1's B side, which reuses the same send path for updates.
4. Run `run_demo.py test`, the 25 B scenarios and `verify_worker_restart.py` after every step.
