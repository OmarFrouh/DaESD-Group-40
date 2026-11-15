import { canonicalJson, nonblank, parseHandoverInput, type HandoverInput, type JsonObject } from './case-data.js';
import { assessment, buildPlan, current, type FollowUpTarget, type Plan } from './communication-workers.js';
import { communicationActions } from './communication-history.js';
import { CONTACT_REQUIRED } from './communication-policy.js';
import { reference } from './communication-data.js';
import { CaseStore, StaleRevisionError, type CaseSnapshot, type NewRecord } from './storage.js';
import { NotificationAdapter, NotificationError, type NotificationRequest, type SimulationControl } from './notification-adapter.js';
import { parseDemoPolicy, type DemoPolicy } from './notification-policy.js';
import type { OperatorCompletion } from './operator-completion.js';

type Context = NonNullable<Plan['followUpContext']>;
export interface SavedSend { route: 'review' | 'followUp'; savedRevision: number; resultsRef: string; followUpContext?: Context }
export interface SavedFollowUp { route: 'more' | 'review'; savedRevision: number; resultsRef: string; followUpContext?: Context }
type Recovery = { route: 'recover'; diagnosticCode: string; diagnosticMessage: string; savedRevision?: number };
class WorkerCheck extends Error { constructor(readonly code: string, message: string) { super(message); } }
function ensure(value: unknown, code: string, message: string): asserts value { if (!value) throw new WorkerCheck(code, message); }
function object(value: unknown): Record<string, unknown> {
  ensure(value && typeof value === 'object' && !Array.isArray(value), 'invalidSubmission', 'Required worker data is missing.');
  return value as Record<string, unknown>;
}
function json(value: unknown): JsonObject { return JSON.parse(canonicalJson(value)) as JsonObject; }
function equal(a: unknown, b: unknown): boolean { return canonicalJson(a) === canonicalJson(b); }
function context(queue: FollowUpTarget[], resultsRef: string, workRef: string): Context {
  const first = queue[0]; ensure(first, 'missingFollowUp', 'No queued follow-up exists.');
  return { recipientRef: first.customerId, priorAttemptRef: first.priorAttemptRef, priorFailureReason: first.reason,
    followUpOutstanding: 'Record observed work. Unresolved contact remains outstanding; acceptance is not contact evidence.',
    priorResultsRef: resultsRef, queue, workRef };
}
function recovery(error: unknown, progress?: number): Recovery {
  return { route: 'recover', diagnosticCode: error instanceof WorkerCheck || error instanceof NotificationError ? error.code :
    error instanceof StaleRevisionError ? 'staleRevision' : 'notificationOrHistoryFailure',
    diagnosticMessage: error instanceof WorkerCheck || error instanceof NotificationError ? error.message : 'Reload and reconcile the saved case before continuing.',
    ...(progress === undefined ? {} : { savedRevision: progress }) };
}
export class NotificationWorkers {
  readonly policy: DemoPolicy;
  constructor(readonly store: CaseStore, readonly adapter: NotificationAdapter, policy: DemoPolicy,
    readonly controls: Partial<Record<string, SimulationControl>> = {}) { this.policy = parseDemoPolicy(policy); }

  private operator(caller: HandoverInput, evidence: OperatorCompletion, elementId: OperatorCompletion['elementId'], submission: unknown): void {
    ensure(evidence && evidence.elementId === elementId && evidence.incidentId === caller.incidentId &&
      evidence.incidentRevision === caller.incidentRevision && equal(evidence.submission, submission), 'operatorContextMismatch', 'The current native task submission and case revision must match.');
    ensure(this.policy.operatorIds.includes(evidence.actorId) && /^\d+-\d+$/.test(evidence.auditLogKey) &&
      Number.isFinite(Date.parse(evidence.timestamp)) && [evidence.processInstanceKey, evidence.elementInstanceKey, evidence.userTaskKey].every(k => /^\d+$/.test(k)),
      'operatorNotPermitted', 'The authenticated completing operator is not enabled by the explicit local rehearsal policy.');
  }
  private progress(caller: HandoverInput, allowed: Set<string>): CaseSnapshot {
    const snapshot = current(this.store, caller, true);
    ensure(snapshot.incident.incidentRevision >= caller.incidentRevision &&
      this.store.changesSince(caller.incidentId, caller.incidentRevision).every(c => allowed.has(c.operationId)),
      'staleRevision', 'Other case work intervened; reloading and re-preparation are required before reconciliation.');
    return snapshot;
  }

  send(value: unknown, completion: OperatorCompletion): { bSend: SavedSend | Recovery } {
    let progress: number | undefined;
    try {
      const root = object(value); const caller = parseHandoverInput(value); const plan = object(root.bPlan); const draft = object(root.bMessageDraft);
      this.operator(caller, completion, 'PrepareCommunication', draft);
      nonblank(draft.messageSummary, 'messageSummary');
      ensure(equal(Object.keys(draft).sort(), ['messageSummary', 'notificationChannel']), 'invalidDraft', 'Use only the two mapped draft fields.');
      ensure(draft.notificationChannel === 'email', 'invalidDraft', 'Only the explicitly configured fictional email simulation is supported.');
      ensure(plan.route === 'prepare' && plan.incidentId === caller.incidentId && plan.assessedRevision === caller.incidentRevision,
        'invalidPlan', 'The prepared plan must match this case and revision.');
      ensure(!this.adapter.unresolved(caller.incidentId).length, 'acceptanceUnknown', 'An earlier unknown simulated acceptance must be explicitly reconciled first.');
      const snapshot = current(this.store, caller, true); const { criteria } = assessment(snapshot);
      ensure(equal(criteria, plan.criteria), 'stalePlan', 'Investigation or lookup criteria changed during message preparation.');
      if (snapshot.incident.handover.riskFinding === 'undetermined') {
        const text = draft.messageSummary.replace(/\b(?:not(?:\s+yet)?|never)\s+confirmed\b/gi, '');
        ensure(!/\bconfirmed\b/i.test(text), 'invalidDraft', 'An undetermined concern must not be described as confirmed.');
      }
      ensure(snapshot.incident.handover.riskFinding !== 'noRisk', 'clearedFindingPolicyRequired', 'A cleared finding requires a communication-policy decision.');
      const batches = snapshot.records.filter(r => r.kind === 'notificationResults' && r.data.stage === 'pendingSend' &&
        equal(r.data.criteria, criteria) && !snapshot.records.some(f => f.data.stage === 'sendComplete' && f.data.batchRef === r.recordId));
      ensure(batches.length <= 1, 'ambiguousBatch', 'More than one pending message batch requires reconciliation.');
      let batch = batches[0];
      // A final result is looked up before fresh planning, so an acknowledged
      // database commit can survive a lost Camunda job-completion response.
      const plannedBatchId = reference('SEND-BATCH', { messageOperationRef: plan.messageOperationRef });
      if (!batch) batch = snapshot.records.find(r => r.recordId === plannedBatchId && r.data.stage === 'pendingSend');
      if (!batch) {
        ensure(snapshot.incident.incidentRevision === caller.incidentRevision, 'staleRevision', 'The saved case changed before the request was frozen.');
        const fresh = buildPlan(snapshot, this.policy.contactCompletion);
        ensure(fresh.route === 'prepare' && equal(fresh.targets, plan.targets) && fresh.messageOperationRef === plan.messageOperationRef,
          'invalidPlan', 'The target set differs from the saved communication assessment.');
        const requests: NotificationRequest[] = fresh.targets.map(t => {
          const destinations = snapshot.orders.filter(o => t.orderLinks.some(l => l.orderId === o.orderId) && o.customerId === t.customerId);
          ensure(destinations.length === t.orderLinks.length && destinations.every(o => o.email === destinations[0]?.email), 'destinationMismatch', 'Resolve one saved destination per affected customer.');
          return { operationId: t.operationId, incidentId: caller.incidentId, customerId: t.customerId, orderIds: t.orderLinks.map(l => l.orderId), intendedAttempt: 1,
            channel: 'email', destination: destinations[0]!.email!, message: { version: typeof criteria.workRequestRef === 'string' ?
              reference('MESSAGE-VERSION', { concernKey: criteria.concernKey, workRequestRef: criteria.workRequestRef }) : criteria.concernKey, purpose: 'incidentConcern',
              subject: snapshot.incident.handover.riskFinding === 'confirmed' ? 'Fictional demo: confirmed product concern' : 'Fictional demo: possible product concern',
              body: `Local simulation only. Product ${criteria.productId}; concern ${snapshot.incident.handover.riskFinding}. Orders: ${t.orderLinks.map(l => l.orderId).join(', ')}. ${draft.messageSummary}` } };
        });
        // Validate every recipient BEFORE reserving or invoking any operation.
        requests.forEach(r => { if (!/^[^\s@]+@brfn\.example$/.test(r.destination)) throw new WorkerCheck('destinationMismatch', 'Only fictional brfn.example contacts are enabled.'); });
        const reserve = reference('RESERVE-SEND', { batchRef: plannedBatchId });
        const result = this.store.saveChange({ incidentId: caller.incidentId, expectedRevision: caller.incidentRevision,
          operationId: reserve, owner: 'B', changeKind: 'freezeNotificationRequests',
          handover: { ...snapshot.incident.handover, notificationResultsRef: plannedBatchId }, records: [{ recordId: plannedBatchId, kind: 'notificationResults',
            data: json({ stage: 'pendingSend', criteria, draft, requests, messageOperationRef: plan.messageOperationRef,
              operatorCompletion: completion, policy: this.policy }) }] });
        progress = result.savedRevision; batch = this.store.listRecords(caller.incidentId).find(r => r.recordId === plannedBatchId)!;
      }
      ensure(equal(batch.data.draft, draft) && equal(batch.data.criteria, criteria) && equal(batch.data.policy, this.policy),
        'operationConflict', 'A frozen message or its completion policy cannot be edited under the same intended operations.');
      const requests = batch.data.requests as unknown as NotificationRequest[];
      ensure(Array.isArray(requests) && requests.length, 'invalidBatch', 'The frozen batch is incomplete.');
      const finalId = reference('SEND-RESULTS', { batchRef: batch.recordId });
      const finalOperation = reference('COMPLETE-SEND', { batchRef: batch.recordId });
      const allowed = new Set([reference('RESERVE-SEND', { batchRef: batch.recordId }), finalOperation,
        ...requests.map(r => reference('RECORD-ATTEMPT', { operationId: r.operationId }))]);
      let latest = this.progress(caller, allowed); progress = latest.incident.incidentRevision;
      const final = latest.records.find(r => r.recordId === finalId);
      if (final) {
        ensure(final.revision === latest.incident.incidentRevision &&
          object(final.data.operatorCompletion).userTaskKey === completion.userTaskKey,
          'staleRevision', 'The earlier send result cannot stand in for a later case revision or new preparation.');
        return { bSend: final.data.workerResult as unknown as SavedSend };
      }
      for (const request of requests) {
        latest = this.progress(caller, allowed);
        const attemptId = reference('ATTEMPT', { operationId: request.operationId });
        const existingAttempt = latest.records.find(r => r.recordId === attemptId);
        if (existingAttempt) {
          ensure(existingAttempt.kind === 'notificationAttempt' && existingAttempt.data.operationId === request.operationId &&
            equal(existingAttempt.data.request, request), 'operationConflict', 'The saved attempt differs from its frozen request.');
          continue;
        }
        ensure(equal(assessment(latest).criteria, criteria) && request.orderIds.every(id => latest.orders.some(o => o.orderId === id &&
          o.customerId === request.customerId && o.email === request.destination)), 'stalePlan', 'Saved recipient data changed; reconcile before sending.');
        const terminal = this.adapter.invoke(request, this.controls[request.customerId] ?? 'accepted');
        const result = this.store.saveChange({ incidentId: caller.incidentId, expectedRevision: latest.incident.incidentRevision,
          operationId: reference('RECORD-ATTEMPT', { operationId: request.operationId }), owner: 'B', changeKind: 'recordNotificationAttempt', records: [{
            recordId: attemptId, kind: 'notificationAttempt', data: json({ ...terminal, status: terminal.outcome, customerId: request.customerId,
              orderIds: request.orderIds, concernKey: criteria.concernKey, channel: request.channel, purpose: request.message.purpose,
              messageVersion: request.message.version, intendedAttempt: request.intendedAttempt, attemptedAt: terminal.timestamp, request,
              operatorCompletion: completion }), links: [{ targetRecordId: batch.recordId, relation: 'notificationResults' }] }] });
        progress = result.savedRevision;
      }
      latest = this.progress(caller, allowed);
      const assessed = buildPlan(latest, this.policy.contactCompletion); const queue = assessed.followUpTargets;
      const result: SavedSend = { route: queue.length ? 'followUp' : 'review', savedRevision: latest.incident.incidentRevision + 1, resultsRef: finalId,
        ...(queue.length ? { followUpContext: context(queue, finalId, finalId) } : {}) };
      const saved = this.store.saveChange({ incidentId: caller.incidentId, expectedRevision: latest.incident.incidentRevision,
        operationId: finalOperation, owner: 'B', changeKind: 'completeNotificationBatch', handover: { ...latest.incident.handover,
          notificationResultsRef: finalId, outstandingActions: communicationActions(latest.incident.handover.outstandingActions,
            assessed.communicationComplete, queue.length > 0, this.policy.contactCompletion === CONTACT_REQUIRED) }, records: [{ recordId: finalId, kind: 'notificationResults',
          data: json({ stage: 'sendComplete', policy: this.policy, batchRef: batch.recordId, followUpQueue: queue, workerResult: result, operatorCompletion: completion,
            ...(typeof criteria.workRequestRef === 'string' ? { workRequestRef: criteria.workRequestRef } : {}) }),
          links: requests.map(r => ({ targetRecordId: reference('ATTEMPT', { operationId: r.operationId }), relation: 'attempt' })) }] });
      progress = saved.savedRevision; return { bSend: result };
    } catch (error) { return { bSend: recovery(error, progress) }; }
  }

  followUp(value: unknown, completion: OperatorCompletion): { bFollowUp: SavedFollowUp | Recovery } {
    let progress: number | undefined;
    try {
      const caller = parseHandoverInput(value); const root = object(value); const submission = object(root.bFollowUpSubmission);
      this.operator(caller, completion, 'FollowUpContact', submission);
      const c = object(root.bFollowUpContext); const workRef = c.workRef; nonblank(workRef, 'workRef');
      ensure(typeof c.recipientRef === 'string' && c.recipientRef === completion.recipientRef && c.priorAttemptRef === completion.priorAttemptRef,
        'operatorContextMismatch', 'Follow-up must match the actual completed task recipient and prior attempt.');
      ensure(equal(Object.keys(submission).sort(), ['followUpAction', 'followUpEvidenceRef', 'followUpOutcome', 'followUpReason']) &&
        typeof submission.followUpAction === 'string' && ['alternateContact', 'manualContact', 'escalate'].includes(submission.followUpAction) &&
        typeof submission.followUpOutcome === 'string' && ['contactEvidenced', 'noContact', 'pending'].includes(submission.followUpOutcome),
        'invalidFollowUp', 'Invalid follow-up action or outcome.');
      nonblank(submission.followUpReason, 'followUpReason');
      const evidenced = submission.followUpOutcome === 'contactEvidenced';
      ensure(!(submission.followUpAction === 'escalate' && evidenced), 'invalidFollowUp', 'Escalation is not evidence of successful contact.');
      ensure(evidenced ? typeof submission.followUpEvidenceRef === 'string' && submission.followUpEvidenceRef.trim() :
        submission.followUpEvidenceRef === null, 'invalidFollowUp', 'Supply evidence only for an evidenced-contact outcome.');
      const operationId = reference('FOLLOWUP-OP', { incidentId: caller.incidentId, workRef, priorAttemptRef: c.priorAttemptRef, userTaskKey: completion.userTaskKey });
      const recordId = reference('FOLLOWUP', { operationId });
      const saved = this.progress(caller, new Set([operationId])); progress = saved.incident.incidentRevision;
      const replay = saved.records.find(r => r.recordId === recordId);
      if (replay) {
        ensure(equal(replay.data.submission, submission) && replay.revision === saved.incident.incidentRevision, 'operationConflict', 'The previous follow-up has different content or a later case change.');
        return { bFollowUp: replay.data.workerResult as unknown as SavedFollowUp };
      }
      ensure(saved.incident.incidentRevision === caller.incidentRevision, 'staleRevision', 'The case changed while follow-up was being recorded.');
      const attempt = saved.records.find(r => r.recordId === c.priorAttemptRef && r.kind === 'notificationAttempt');
      ensure(attempt && attempt.data.customerId === c.recipientRef, 'invalidFollowUp', 'The prior attempt does not belong to this incident/customer.');
      const work = saved.records.find(r => r.recordId === workRef && r.kind === 'notificationResults');
      const baseQueue = work ? work.data.followUpQueue as unknown as FollowUpTarget[] : buildPlan(saved, this.policy.contactCompletion).followUpTargets;
      ensure(Array.isArray(baseQueue), 'invalidFollowUp', 'Saved follow-up queue missing.');
      const communicationCriteria = assessment(saved).criteria;
      if (!work) ensure(reference('FOLLOWUP-WORK', { incidentId: caller.incidentId, concernKey: communicationCriteria.concernKey, followUpTargets: baseQueue,
        ...(typeof communicationCriteria.workRequestRef === 'string' ? { workRequestRef: communicationCriteria.workRequestRef } : {}) }) === workRef,
        'invalidFollowUp', 'Unrecognized assessment follow-up queue.');
      const remaining = baseQueue.filter(item => !saved.records.some(r => r.kind === 'followUp' && r.data.workRef === workRef && r.data.priorAttemptRef === item.priorAttemptRef));
      ensure(equal(remaining, c.queue) && remaining[0]?.priorAttemptRef === attempt.recordId && remaining[0]?.customerId === c.recipientRef,
        'staleFollowUpQueue', 'Follow-up queue was changed or already advanced.');
      if (evidenced) {
        const evidence = saved.records.find(r => r.recordId === submission.followUpEvidenceRef);
        ensure(evidence && ['evidence', 'followUp'].includes(evidence.kind) && evidence.data.evidenceType === 'customerContact' &&
          evidence.data.customerId === c.recipientRef && evidence.data.concernKey === attempt.data.concernKey &&
          Array.isArray(evidence.data.orderIds) && (attempt.data.orderIds as string[]).every(id => (evidence.data.orderIds as string[]).includes(id)),
          'contactEvidenceMissing', 'Evidence must resolve to saved customer contact covering this attempt and concern.');
      }
      const next = remaining.slice(1); const resultsRef = reference('FOLLOWUP-RESULTS', { operationId });
      const result: SavedFollowUp = { route: next.length ? 'more' : 'review', savedRevision: caller.incidentRevision + 1, resultsRef,
        ...(next.length ? { followUpContext: context(next, resultsRef, workRef) } : {}) };
      const records: NewRecord[] = [
        ...(!work ? [{ recordId: workRef, kind: 'notificationResults' as const, data: json({ stage: 'followUpQueue', followUpQueue: baseQueue }) }] : []),
        { recordId, kind: 'followUp', data: json({ ...submission, submission, customerId: c.recipientRef, priorAttemptRef: attempt.recordId,
          workRef, operatorCompletion: completion, workerResult: result, simulated: true }), links: [
          { targetRecordId: attempt.recordId, relation: 'priorAttempt' }, { targetRecordId: workRef, relation: 'work' },
          ...(evidenced ? [{ targetRecordId: submission.followUpEvidenceRef as string, relation: 'contactEvidence' }] : [])] },
        { recordId: resultsRef, kind: 'notificationResults', data: json({ stage: 'followUpResult', policy: this.policy, followUpQueue: baseQueue, workRef, followUpRef: recordId }),
          links: saved.records.filter(r => r.kind === 'notificationAttempt').map(r => ({ targetRecordId: r.recordId, relation: 'attempt' })) },
      ];
      const projected: CaseSnapshot = { ...saved, records: [...saved.records, ...records.map(r => ({ recordId: r.recordId, incidentId: caller.incidentId,
        revision: result.savedRevision, owner: 'B' as const, kind: r.kind, data: r.data }))], links: [...saved.links, ...records.flatMap(r =>
        (r.links ?? []).map(l => ({ sourceRecordId: r.recordId, targetRecordId: l.targetRecordId, relation: l.relation })))] };
      const complete = buildPlan(projected, this.policy.contactCompletion).communicationComplete;
      if (complete && typeof communicationCriteria.workRequestRef === 'string') records[records.length - 1]!.data.completedWorkRef = communicationCriteria.workRequestRef;
      const actions = complete ? saved.incident.handover.outstandingActions.filter(a => !['customerCommunication', 'followUp', 'contactCompletionPolicy'].includes(a)) :
        [...new Set([...saved.incident.handover.outstandingActions, 'customerCommunication', 'followUp'])];
      const change = this.store.saveChange({ incidentId: caller.incidentId, expectedRevision: caller.incidentRevision, operationId, owner: 'B',
        changeKind: 'recordOperatorFollowUp', handover: { ...saved.incident.handover, notificationResultsRef: resultsRef, outstandingActions: actions }, records });
      progress = change.savedRevision; return { bFollowUp: result };
    } catch (error) { return { bFollowUp: recovery(error, progress) }; }
  }
}
