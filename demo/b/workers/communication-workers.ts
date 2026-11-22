import { canonicalJson, parseHandoverInput, type Handover, type HandoverInput, type JsonObject } from './case-data.js';
import { concernKey, orderLinks, reference } from './communication-data.js';
import { CaseStore, StaleRevisionError, type CaseSnapshot, type StoredRecord } from './storage.js';
import { activeCommunicationWork, investigationFulfilled } from './further-work.js';
import { CONTACT_REQUIRED, type CommunicationCompletionRule } from './communication-policy.js';
import { attemptForWork, contactFor, repeatScope, recipientHistory } from './communication-history.js';

type Failure = { diagnosticCode: string; diagnosticMessage: string };
type LoadFailure = Failure & { status: 'invalidInput' | 'missingIncident' | 'stale' | 'failed' };
type Loaded = { status: 'loaded'; snapshot: HandoverInput; priorResultsRef: string | null; priorAttemptCount: number };
export type LoadResult = Loaded | LoadFailure;
export interface Recipient { customerId: string; orderLinks: Handover['orderLinks'] }
export interface Target extends Recipient { operationId: string }
export interface FollowUpTarget { customerId: string; priorAttemptRef: string; reason: string; orderIds: string[] }
interface Criteria extends JsonObject {
  productId: string; producerId: string; lookupStatus: 'matched' | 'noMatches';
  eligibilityPolicy: 'fulfilled-demo-v1'; lookupEvidenceRef: string; concernKey: string;
}
export interface Plan {
  route: 'prepare' | 'followUp' | 'zeroRecipients' | 'review';
  incidentId: string; assessedRevision: number; concernKey: string;
  criteria: Criteria; recipients: Recipient[]; targets: Target[]; followUpTargets: FollowUpTarget[];
  priorResultsRef: string | null; pendingWork: string[];
  communicationChecked: boolean; communicationComplete: boolean;
  acceptedWithoutContact: string[];
  messageOperationRef?: string;
  prepareContext?: { concernStatus: string; productRef: string; recipientCount: number; targetOrderRefs: string; priorResultsRef: string };
  followUpContext?: { recipientRef: string; priorAttemptRef: string; priorFailureReason: string; followUpOutstanding: string; priorResultsRef: string;
    queue: FollowUpTarget[]; workRef: string };
  zeroOperationId?: string; zeroRecordId?: string;
  zeroAssessmentRef?: string;
  workRequestRef?: string;
  scopeDecisionRequired?: { customerIds: string[]; orderIds: string[] };
}
export type PlanResult = Plan | (Failure & { route: 'failed' });
export type ZeroResult = { status: 'saved'; savedRevision: number; lookupRef: string } | (Failure & { status: 'failed' });

class CheckFailure extends Error {
  constructor(readonly code: string, message: string, readonly status: LoadFailure['status'] = 'failed') { super(message); }
}
function check(condition: unknown, code: string, message: string): asserts condition {
  if (!condition) throw new CheckFailure(code, message);
}
function failure(error: unknown): Failure {
  return error instanceof CheckFailure ? { diagnosticCode: error.code, diagnosticMessage: error.message }
    : error instanceof StaleRevisionError ? { diagnosticCode: 'staleRevision', diagnosticMessage: 'Reload the saved case before continuing.' }
    : { diagnosticCode: 'storageOrHistoryFailure', diagnosticMessage: 'The case or history could not be validated; repair it before continuing.' };
}
function input(value: unknown): HandoverInput {
  try { return parseHandoverInput(value); }
  catch { throw new CheckFailure('invalidCallerInput', 'The four caller variables do not match the handover contract.', 'invalidInput'); }
}
function asObject(value: unknown): Record<string, unknown> {
  check(value !== null && typeof value === 'object' && !Array.isArray(value), 'invalidWorkerContext', 'The previous task result is missing or invalid.');
  return value as Record<string, unknown>;
}
function same(a: unknown, b: unknown): boolean { return canonicalJson(a) === canonicalJson(b); }
export function zeroCriteriaMatch(actual: unknown, wanted: unknown): boolean {
  if (!actual || typeof actual !== 'object' || Array.isArray(actual) || !wanted || typeof wanted !== 'object' || Array.isArray(wanted)) return false;
  const a = { ...actual as Record<string, unknown> }; const b = { ...wanted as Record<string, unknown> };
  if (b.workRequestRef === undefined) delete a.workRequestRef;
  return same(a, b);
}
export function current(store: CaseStore, caller: HandoverInput, allowReplay = false): CaseSnapshot {
  const saved = store.readCase(caller.incidentId);
  if (!saved) throw new CheckFailure('incidentNotFound', 'The incident does not exist in the shared store.', 'missingIncident');
  if (!allowReplay && saved.incident.incidentRevision !== caller.incidentRevision) {
    throw new CheckFailure('staleRevision', 'The caller revision differs from the saved incident.', 'stale');
  }
  check(saved.incident.state === 'open', 'caseClosed', 'The saved incident is already closed.');
  // B may have updated its own work/reference fields during this visit. A's
  // investigation fields must still match; use saved B history/actions below.
  for (const key of ['productId', 'producerId', 'riskFinding', 'findings', 'saleStatus', 'orderLookupStatus', 'evidenceReferences'] as const) {
    check(same(caller.handover[key], saved.incident.handover[key]), 'snapshotMismatch', `The caller ${key} differs from the saved case.`);
  }
  try {
    check(same(orderLinks(caller.handover.orderLinks), orderLinks(saved.incident.handover.orderLinks)), 'snapshotMismatch', 'Caller order links differ from the saved case.');
  } catch (error) { if (error instanceof CheckFailure) throw error; throw new CheckFailure('conflictingOrderLinks', 'Duplicate order links disagree.'); }
  for (const ref of new Set([caller.handover.notificationResultsRef, saved.incident.handover.notificationResultsRef])) {
    if (ref !== null) {
      check(saved.records.some(r => r.recordId === ref && r.kind === 'notificationResults'), 'missingPriorResults', 'Referenced notification results are missing for this incident.');
      const linked = saved.links.filter(l => (l.targetRecordId === ref && l.relation === 'notificationResults') ||
        (l.sourceRecordId === ref && l.relation === 'attempt'));
      const result = saved.records.find(r => r.recordId === ref)!;
      check(result.data.assessmentType === 'zeroRecipients' || result.data.stage === 'pendingSend' || linked.some(l => saved.records.some(r =>
        (r.recordId === l.sourceRecordId || r.recordId === l.targetRecordId) && r.kind === 'notificationAttempt')),
        'missingPriorAttempts', 'A prior results reference has no saved attempt history.');
    }
  }
  for (const ref of saved.incident.handover.evidenceReferences) {
    check(saved.records.some(r => r.recordId === ref && ['evidence', 'investigation'].includes(r.kind)), 'missingEvidence', 'Investigation evidence cannot be resolved for this incident.');
  }
  return saved;
}

export function assessment(snapshot: CaseSnapshot): { criteria: Criteria; recipients: Recipient[] } {
  const h = snapshot.incident.handover;
  check(snapshot.product && snapshot.product.producerId === h.producerId, 'productUnavailable', 'Resolve the affected product and producer before communication.');
  check(snapshot.product.saleStatus === h.saleStatus, 'listingMismatch', 'The handover sale status differs from the actual listing.');
  check(h.orderLookupStatus === 'matched' || h.orderLookupStatus === 'noMatches',
    h.orderLookupStatus === 'notRun' ? 'lookupNotRun' : 'lookupFailed', 'A failed or unattempted lookup is unresolved, not zero recipients.');
  const lookups = snapshot.records.filter(r => r.kind === 'lookup');
  const lookup = lookups.at(-1);
  check(lookup && lookup.data.productId === h.productId && lookup.data.status === h.orderLookupStatus,
    'lookupEvidenceMissing', 'A matching saved completed lookup is required.');
  check(same(orderLinks(lookup.data.orderLinks as Handover['orderLinks']), orderLinks(h.orderLinks)), 'lookupEvidenceMismatch', 'Saved lookup evidence and handover links disagree.');
  check(snapshot.orders.every(o => o.fulfilmentStatus === 'fulfilled'), 'eligibilityPolicyRequired',
    'This rehearsal supports fulfilled purchases only; other fulfilment states need an eligibility decision.');
  const actualLinks = snapshot.orders.map(o => ({ orderId: o.orderId, fulfilmentStatus: o.fulfilmentStatus }));
  check(same(orderLinks(actualLinks), orderLinks(h.orderLinks)), 'purchaseMismatch', 'Handover links do not match the affected product purchases.');
  check((h.orderLookupStatus === 'noMatches') === (snapshot.orders.length === 0), 'lookupStatusMismatch', 'The lookup status contradicts the actual purchase set.');
  const groups = new Map<string, Recipient>();
  for (const o of snapshot.orders) {
    check(typeof o.email === 'string' && o.email.trim(), 'destinationUnavailable', 'An affected customer needs a usable contact destination.');
    const group = groups.get(o.customerId) ?? { customerId: o.customerId, orderLinks: [] };
    group.orderLinks.push({ orderId: o.orderId, fulfilmentStatus: o.fulfilmentStatus }); groups.set(o.customerId, group);
  }
  const work = activeCommunicationWork(snapshot);
  check(!work || work.data.action !== 'both' || investigationFulfilled(snapshot, work), 'investigationFirstRequired', 'A must fulfil the linked investigation request before combined communication resumes.');
  return { criteria: { productId: snapshot.product.productId, producerId: snapshot.product.producerId,
    lookupStatus: h.orderLookupStatus, eligibilityPolicy: 'fulfilled-demo-v1', lookupEvidenceRef: lookup.recordId, concernKey: concernKey(h),
    ...(work ? { workRequestRef: work.recordId } : {}) },
    recipients: [...groups.values()].sort((a, b) => a.customerId < b.customerId ? -1 : a.customerId > b.customerId ? 1 : 0) };
}

export function buildPlan(snapshot: CaseSnapshot, completionRule: CommunicationCompletionRule = CONTACT_REQUIRED): Plan {
  const { criteria, recipients } = assessment(snapshot);
  const work = activeCommunicationWork(snapshot);
  if (work) criteria.workRequestRef = work.recordId;
  const h = snapshot.incident.handover;
  const scope = repeatScope(snapshot);
  const attempts = snapshot.records.filter(r => r.kind === 'notificationAttempt');
  const operationIds = new Set<string>();
  for (const attempt of attempts) {
    const d = attempt.data;
    check(typeof d.operationId === 'string' && d.operationId.trim() && !operationIds.has(d.operationId), 'invalidAttemptHistory', 'Attempt operation identities are missing or duplicated.');
    operationIds.add(d.operationId);
    check(typeof d.concernKey === 'string' && d.concernKey.trim() && typeof d.customerId === 'string' && d.customerId.trim() &&
      Array.isArray(d.orderIds) && d.orderIds.length && d.orderIds.every(id => typeof id === 'string' && id.trim()) &&
      typeof d.status === 'string' && ['accepted', 'failed', 'pending', 'unknown'].includes(d.status),
      'invalidAttemptHistory', 'Attempt scope or outcome needs reconciliation.');
    check(d.status !== 'pending' && d.status !== 'unknown', 'acceptanceUnresolved',
      'Reconcile uncertain prior acceptance before planning another send, including a revised message.');
    check(snapshot.links.some(l => l.sourceRecordId === attempt.recordId && l.relation === 'notificationResults' &&
      snapshot.records.some(r => r.recordId === l.targetRecordId && r.kind === 'notificationResults')), 'missingPriorResults', 'A saved attempt is missing its results record.');
    if (d.concernKey === criteria.concernKey) check(recipients.some(r => r.customerId === d.customerId &&
      (d.orderIds as string[]).every(id => r.orderLinks.some(l => l.orderId === id))),
      'invalidAttemptOrders', 'A current-message attempt does not match this customer and product purchase set.');
  }
  const targets: Target[] = []; const followUpTargets: FollowUpTarget[] = []; const acceptedWithoutContact: string[] = [];
  for (const recipient of recipients) {
    const selected = !scope || scope.targetIds.includes(recipient.customerId);
    const history = recipientHistory(snapshot, recipient.customerId, criteria.concernKey);
    const covered = new Set<string>();
    for (const attempt of history) {
      const ids = attempt.data.orderIds as string[];
      check(ids.every(id => recipient.orderLinks.some(l => l.orderId === id)), 'invalidAttemptOrders', 'Prior attempt orders do not belong to the affected customer.');
      ids.forEach(id => covered.add(id));
    }
    const pending = selected ? recipient.orderLinks.filter(l => (work && scope && scope.work.recordId === work.recordId) ?
      !history.some(a => (a.data.orderIds as string[]).includes(l.orderId) && attemptForWork(snapshot, a, work)) : !covered.has(l.orderId)) : [];
    if (pending.length) targets.push({ customerId: recipient.customerId, orderLinks: pending,
      operationId: reference('NOTIFY-OP', { incidentId: snapshot.incident.incidentId, customerId: recipient.customerId,
        concernKey: criteria.concernKey, orderIds: pending.map(l => l.orderId).sort(), purpose: 'incidentConcern', channel: 'email', intendedAttempt: 1,
        ...(work ? { workRequestRef: work.recordId } : {}) }) });
    // Keep accepted history; only a failed latest attempt or explicitly saved
    // unresolved follow-up creates this task. Acceptance itself is not contact.
    const latestByOrder = new Map<string, StoredRecord>();
    for (const attempt of history) for (const id of attempt.data.orderIds as string[]) {
      const previous = latestByOrder.get(id);
      check(!previous || previous.revision !== attempt.revision, 'ambiguousAttemptHistory', 'Overlapping attempts at the same revision need reconciliation.');
      latestByOrder.set(id, attempt);
    }
    for (const latest of new Set(latestByOrder.values())) if (![...latestByOrder].filter(([, a]) => a === latest).every(([id]) => contactFor(snapshot, latest, id))) {
      if (latest.data.status === 'accepted' && !acceptedWithoutContact.includes(recipient.customerId)) acceptedWithoutContact.push(recipient.customerId);
      const followUps = snapshot.records.filter(r => r.kind === 'followUp' && snapshot.links.some(l =>
        l.sourceRecordId === r.recordId && l.targetRecordId === latest.recordId && l.relation === 'priorAttempt'));
      if (latest.data.status === 'failed' || followUps.length) followUpTargets.push({ customerId: recipient.customerId,
        priorAttemptRef: latest.recordId, reason: typeof latest.data.reason === 'string' ? latest.data.reason : 'Contact is unresolved; prior outcome is retained.',
        orderIds: [...latestByOrder].filter(([, a]) => a.recordId === latest.recordId).map(([id]) => id) });
    }
  }
  // A newer accepted resend must not erase unresolved work on an earlier failed
  // attempt, including attempts retained across a change of findings.
  if (completionRule !== CONTACT_REQUIRED) for (const attempt of attempts.filter(a => a.data.status === 'failed')) {
    const ids = (attempt.data.orderIds as string[]).filter(id => recipients.some(r => r.customerId === attempt.data.customerId && r.orderLinks.some(l => l.orderId === id)));
    if (ids.length && !ids.every(id => contactFor(snapshot, attempt, id)) && !followUpTargets.some(t => t.priorAttemptRef === attempt.recordId)) {
      followUpTargets.push({ customerId: String(attempt.data.customerId), priorAttemptRef: attempt.recordId,
        reason: 'Earlier failed sending still has unresolved follow-up.', orderIds: ids });
    }
  }
  const plan: Plan = { route: 'review', incidentId: snapshot.incident.incidentId, assessedRevision: snapshot.incident.incidentRevision,
    concernKey: criteria.concernKey, criteria, recipients, targets, followUpTargets, priorResultsRef: h.notificationResultsRef,
    pendingWork: [...h.outstandingActions], communicationChecked: false, communicationComplete: false, acceptedWithoutContact };
  if (work) plan.workRequestRef = work.recordId;
  const additionalOrders = scope ? recipients.flatMap(r => r.orderLinks.filter(l => !scope.orderIds.includes(l.orderId)).map(l => ({ customerId: r.customerId, orderId: l.orderId }))) : [];
  const uncoveredExcluded = scope ? recipients.filter(r => !scope.targetIds.includes(r.customerId) && r.orderLinks.some(l =>
    !attempts.some(a => a.data.customerId === r.customerId && scope.retainedAttemptRefs.includes(a.recordId) && (a.data.orderIds as string[]).includes(l.orderId)))) : [];
  if (additionalOrders.length || uncoveredExcluded.length) {
    plan.targets = []; plan.communicationChecked = true;
    plan.scopeDecisionRequired = { customerIds: [...new Set([...additionalOrders.map(o => o.customerId), ...uncoveredExcluded.map(r => r.customerId)])].sort(),
      orderIds: [...new Set([...additionalOrders.map(o => o.orderId), ...uncoveredExcluded.flatMap(r => r.orderLinks.map(l => l.orderId))])].sort() };
    plan.pendingWork = [...new Set([...plan.pendingWork, 'recipientScopeDecision'])];
  } else if (!recipients.length) {
    const identity = { incidentId: snapshot.incident.incidentId, criteria };
    plan.zeroOperationId = reference('ZERO-OP', identity); plan.zeroRecordId = reference('ZERO', identity);
    const previous = snapshot.records.find(r => r.kind === 'notificationResults' && r.data.assessmentType === 'zeroRecipients' && zeroCriteriaMatch(r.data.criteria, criteria));
    if (previous) { plan.communicationChecked = true; plan.communicationComplete = true; plan.zeroAssessmentRef = previous.recordId; }
    else plan.route = 'zeroRecipients';
  } else if (targets.length) {
    check(h.riskFinding !== 'noRisk', 'clearedFindingPolicyRequired', 'Outstanding communication for a cleared finding needs a policy decision.');
    plan.route = 'prepare';
    plan.messageOperationRef = reference('MESSAGE-PLAN', { incidentId: plan.incidentId, concernKey: plan.concernKey, targets });
    plan.prepareContext = { concernStatus: h.riskFinding === 'confirmed' ? 'Confirmed concern' : 'Suspected concern',
      productRef: criteria.productId, recipientCount: targets.length, targetOrderRefs: targets.flatMap(t => t.orderLinks.map(l => l.orderId)).join(', '),
      priorResultsRef: h.notificationResultsRef ?? 'None' };
  } else if (followUpTargets.length) {
    plan.route = 'followUp'; const next = followUpTargets[0]!;
    plan.followUpContext = { recipientRef: next.customerId, priorAttemptRef: next.priorAttemptRef, priorFailureReason: next.reason,
      followUpOutstanding: 'Record the action, observed outcome and any contact evidence. Unresolved work remains open.', priorResultsRef: h.notificationResultsRef ?? 'See saved attempt history',
      queue: followUpTargets, workRef: reference('FOLLOWUP-WORK', { incidentId: plan.incidentId, concernKey: plan.concernKey, followUpTargets,
        ...(work ? { workRequestRef: work.recordId } : {}) }) };
  } else {
    plan.communicationChecked = true;
    plan.communicationComplete = completionRule !== CONTACT_REQUIRED || acceptedWithoutContact.length === 0;
    if (!plan.communicationComplete) plan.pendingWork = [...new Set([...plan.pendingWork, 'contactCompletionPolicy'])];
  }
  return plan;
}

export class CommunicationWorkers {
  constructor(readonly store: CaseStore, readonly completionRule: CommunicationCompletionRule = CONTACT_REQUIRED) {}
  load(value: unknown): { bLoad: LoadResult } {
    try {
      const caller = input(value); const saved = current(this.store, caller);
      return { bLoad: { status: 'loaded', snapshot: { incidentId: caller.incidentId,
        incidentRevision: saved.incident.incidentRevision, handover: saved.incident.handover, handoverMode: caller.handoverMode },
        priorResultsRef: saved.incident.handover.notificationResultsRef,
        priorAttemptCount: saved.records.filter(r => r.kind === 'notificationAttempt').length } };
    } catch (error) { return { bLoad: { status: error instanceof CheckFailure ? error.status : 'failed', ...failure(error) } }; }
  }
  assess(value: unknown): { bPlan: PlanResult } {
    try {
      const caller = input(value); const loaded = asObject(asObject(value).bLoad);
      check(loaded.status === 'loaded', 'incidentNotLoaded', 'Load the saved incident before assessing communication.');
      const prior = input(loaded.snapshot);
      const saved = current(this.store, caller);
      const communicationLoop = saved.records.some(r => r.kind === 'reviewDecision' && r.revision === caller.incidentRevision &&
        r.data.decision === 'communication' && r.data.reviewerAuthorised === true);
      check(prior.incidentId === caller.incidentId && (prior.incidentRevision === caller.incidentRevision ||
        (communicationLoop && prior.incidentRevision < caller.incidentRevision)), 'staleLoadContext', 'The load result is for a different case or revision.');
      // Both modes check the same saved work; reviewOnly cannot skip pending sends.
      return { bPlan: buildPlan(saved, this.completionRule) };
    } catch (error) { return { bPlan: { route: 'failed', ...failure(error) } }; }
  }
  recordNoRecipients(value: unknown): { bZero: ZeroResult } {
    try {
      const caller = input(value); const plan = asObject(asObject(value).bPlan);
      check(plan.route === 'zeroRecipients' && plan.incidentId === caller.incidentId && plan.assessedRevision === caller.incidentRevision,
        'invalidZeroPlan', 'A successful zero-recipient assessment for this case and revision is required.');
      const saved = current(this.store, caller, true);
      const prior = saved.records.find(r => r.recordId === plan.zeroRecordId && r.kind === 'notificationResults' && r.data.assessmentType === 'zeroRecipients');
      if (prior && prior.data.assessedRevision === caller.incidentRevision && same(prior.data.criteria, plan.criteria)) {
        check(prior.revision === saved.incident.incidentRevision && plan.zeroOperationId === reference('ZERO-OP', { incidentId: caller.incidentId, criteria: plan.criteria }) &&
          prior.recordId === reference('ZERO', { incidentId: caller.incidentId, criteria: plan.criteria }), 'staleRevision', 'The earlier zero result cannot represent later case work.');
        return { bZero: { status: 'saved', savedRevision: prior.revision, lookupRef: prior.recordId } };
      }
      const { criteria, recipients } = assessment(saved);
      check(!recipients.length && Array.isArray(plan.recipients) && !plan.recipients.length && Array.isArray(plan.targets) && !plan.targets.length && same(plan.criteria, criteria),
        'invalidZeroPlan', 'The saved lookup or actual purchases do not support the supplied empty result.');
      const identity = { incidentId: caller.incidentId, criteria };
      const operationId = reference('ZERO-OP', identity); const recordId = reference('ZERO', identity);
      check(plan.zeroOperationId === operationId && plan.zeroRecordId === recordId, 'invalidZeroPlan', 'The zero-result identity differs from its assessment criteria.');
      const result = this.store.saveChange({ incidentId: caller.incidentId, expectedRevision: caller.incidentRevision,
        operationId, owner: 'B', changeKind: 'recordZeroRecipients', handover: { ...saved.incident.handover,
          outstandingActions: saved.incident.handover.outstandingActions.filter(a => a !== 'customerCommunication') },
        records: [{ recordId, kind: 'notificationResults', data: { assessmentType: 'zeroRecipients', criteria,
          assessedRevision: caller.incidentRevision, recipientCount: 0 }, links: [{ targetRecordId: criteria.lookupEvidenceRef, relation: 'basedOnLookup' }] }] });
      check(result.savedRevision === result.currentRevision, 'staleRevision', 'Later case work exists; reload before using the earlier zero result.');
      return { bZero: { status: 'saved', savedRevision: result.savedRevision, lookupRef: recordId } };
    } catch (error) { return { bZero: { status: 'failed', ...failure(error) } }; }
  }
}
