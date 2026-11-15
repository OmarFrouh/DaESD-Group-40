import { canonicalJson, parseHandoverInput, type HandoverInput, type JsonObject } from './case-data.js';
import { current } from './communication-workers.js';
import { reference } from './communication-data.js';
import { analyseReview, type ReviewAnalysis } from './review-evidence.js';
import { parseReviewPolicy, reviewCompletionRule, type ReviewPolicy } from './review-policy.js';
import { investigationFulfilled, communicationFulfilled, pendingFurtherWork } from './further-work.js';
import { CaseStore, StaleRevisionError, type CaseSnapshot, type NewRecord } from './storage.js';
import type { OperatorCompletion } from './operator-completion.js';

export type BResult = { incidentId: string; action: 'closed'; authorisedReviewId: string } |
  { incidentId: string; action: 'investigate' | 'both'; furtherWorkRef: string };
export interface ReadyEvidence { status: 'ready'; incidentId: string; reviewedRevision: number; fingerprint: string;
  closureBlockers: string[]; reviewContext: ReviewAnalysis['reviewContext'] }
type Issue = { diagnosticCode: string; diagnosticMessage: string };
export type EvidenceResult = ReadyEvidence | (Issue & { status: 'failed' });
export type ReviewResult = { route: 'return'; savedRevision: number; reviewerAuthorised: true; requiredActionsComplete?: true; result: BResult } |
  { route: 'communication'; savedRevision: number; reviewerAuthorised: true; workRef: string } |
  (Issue & { route: 'correct' | 'recover'; feedback: string });
interface Submission { reviewDecision: 'closed' | 'communication' | 'investigate' | 'both'; reviewReason: string; requestedWork: string | null }
class ReviewCheck extends Error {
  constructor(readonly code: string, message: string, readonly route: 'correct' | 'recover' = 'recover') { super(message); }
}
function check(value: unknown, code: string, message: string, route: 'correct' | 'recover' = 'recover'): asserts value {
  if (!value) throw new ReviewCheck(code, message, route);
}
function object(value: unknown): Record<string, unknown> {
  check(value && typeof value === 'object' && !Array.isArray(value), 'invalidReviewContext', 'The review context is missing.');
  return value as Record<string, unknown>;
}
function same(a: unknown, b: unknown): boolean { return canonicalJson(a) === canonicalJson(b); }
function json(value: unknown): JsonObject { return JSON.parse(canonicalJson(value)) as JsonObject; }
function issue(error: unknown): Issue {
  return { diagnosticCode: error instanceof ReviewCheck ? error.code : error instanceof StaleRevisionError ? 'staleRevision' : 'reviewEvidenceUnavailable',
    diagnosticMessage: error instanceof ReviewCheck ? error.message : 'Reload the saved case and repair missing, stale or unreconciled review evidence.' };
}
function submission(value: unknown): Submission {
  const s = object(value);
  check(same(Object.keys(s).sort(), ['requestedWork', 'reviewDecision', 'reviewReason']) && typeof s.reviewDecision === 'string' &&
    ['closed', 'communication', 'investigate', 'both'].includes(s.reviewDecision) && typeof s.reviewReason === 'string' && s.reviewReason.trim(),
    'invalidReviewSubmission', 'Choose a valid decision and give a nonblank reason.', 'correct');
  check(s.reviewDecision === 'closed' ? (s.requestedWork === null || (typeof s.requestedWork === 'string' && !s.requestedWork.trim())) :
    typeof s.requestedWork === 'string' && s.requestedWork.trim(), 'requestedWorkRequired',
    'Further work requires a nonblank requested-work description; closure must not hide new requested work.', 'correct');
  return s as unknown as Submission;
}
function workItems(s: Submission, snapshot: CaseSnapshot) {
  const text = s.requestedWork ?? '';
  const labelled = (label: string): string | undefined => new RegExp(`^${label}:\\s*(.+)$`, 'im').exec(text)?.[1]?.trim();
  const investigation = s.reviewDecision === 'both' ? labelled('Investigation') : s.reviewDecision === 'investigate' ? text.trim() : undefined;
  const communication = s.reviewDecision === 'both' ? labelled('Communication') : s.reviewDecision === 'communication' ? text.trim() : undefined;
  if (s.reviewDecision === 'both') check(investigation && communication && investigation !== communication, 'combinedWorkRequired',
    'Give two distinct lines: Investigation: <work> and Communication: <work>. A investigates first.', 'correct');
  const recipients = labelled('Recipients'); let targetIds: string[] | null = null;
  if (recipients) {
    const known = [...new Set(snapshot.orders.map(o => o.customerId))];
    targetIds = recipients.toLowerCase() === 'all' ? known : [...new Set(recipients.split(',').map(id => id.trim()))].sort();
    check(targetIds.every(id => known.includes(id)), 'unknownRequestedRecipient', 'Recipients must identify actual affected customers, or all.', 'correct');
  }
  return { investigationActions: investigation ? [investigation] : [], communicationActions: communication ? [communication] : [], communicationTargetIds: targetIds };
}

export class ReviewWorkers {
  readonly policy: ReviewPolicy;
  constructor(readonly store: CaseStore, policy: ReviewPolicy) { this.policy = parseReviewPolicy(policy); }
  private authority(caller: HandoverInput, evidence: OperatorCompletion, submitted: unknown): void {
    check(evidence && evidence.elementId === 'AuthorisedReview' && evidence.incidentId === caller.incidentId &&
      evidence.incidentRevision === caller.incidentRevision && same(evidence.submission, submitted), 'reviewOccurrenceMismatch', 'The decision must match the actual completed review task and revision.');
    check(this.policy.reviewerIds.includes(evidence.actorId) && /^\d+-\d+$/.test(evidence.auditLogKey) &&
      Number.isFinite(Date.parse(evidence.timestamp)) && [evidence.processInstanceKey, evidence.elementInstanceKey, evidence.userTaskKey].every(k => /^\d+$/.test(k)),
      'reviewerNotAuthorised', 'The authenticated completing user is not a reviewer in the explicitly enabled local policy.');
  }
  assemble(value: unknown): { bEvidence: EvidenceResult } {
    try {
      const caller = parseHandoverInput(value); const root = object(value); const previous = root.bReview;
      const feedback = previous && typeof previous === 'object' && typeof (previous as Record<string, unknown>).feedback === 'string' ?
        String((previous as Record<string, unknown>).feedback) : '';
      const analysis = analyseReview(current(this.store, caller), feedback, reviewCompletionRule(this.policy));
      return { bEvidence: { status: 'ready', incidentId: caller.incidentId, reviewedRevision: caller.incidentRevision,
        fingerprint: analysis.fingerprint, closureBlockers: analysis.closureBlockers, reviewContext: analysis.reviewContext } };
    } catch (error) { return { bEvidence: { status: 'failed', ...issue(error) } }; }
  }
  review(value: unknown, completion: OperatorCompletion): { bReview: ReviewResult } {
    try {
      const caller = parseHandoverInput(value); const root = object(value);
      this.authority(caller, completion, root.bReviewSubmission);
      const submitted = submission(root.bReviewSubmission); const evidence = object(root.bEvidence);
      check(evidence.status === 'ready' && evidence.incidentId === caller.incidentId && evidence.reviewedRevision === caller.incidentRevision &&
        typeof evidence.fingerprint === 'string', 'staleReviewContext', 'Review evidence must match the actual reviewed case revision.');
      check(completion.reviewContext && same(completion.reviewContext, evidence.reviewContext), 'reviewDisplayMismatch', 'The actual review Form context differs from the assembled saved evidence.');
      const operationId = reference('REVIEW-OP', { incidentId: caller.incidentId, processInstanceKey: completion.processInstanceKey,
        elementInstanceKey: completion.elementInstanceKey, userTaskKey: completion.userTaskKey });
      const reviewId = reference('REVIEW', { operationId });
      const prior = this.store.listRecords(caller.incidentId, 'reviewDecision').find(r => r.recordId === reviewId);
      if (prior) {
        check(same(prior.data.submission, submitted) && same(prior.data.policy, this.policy) && prior.data.fingerprint === evidence.fingerprint &&
          this.store.getIncident(caller.incidentId)?.incidentRevision === prior.revision, 'staleReviewReplay', 'The earlier review has changed content or a later case revision.');
        if (submitted.reviewDecision === 'closed') check(!analyseReview(this.store.readCase(caller.incidentId)!, '', reviewCompletionRule(this.policy)).closureBlockers.length,
          'requiredActionsIncomplete', 'The previously authorised closure is no longer supported by the current saved evidence.');
        return { bReview: prior.data.workerResult as unknown as ReviewResult };
      }
      const snapshot = current(this.store, caller); const context = object(evidence.reviewContext);
      const analysis = analyseReview(snapshot, typeof context.reviewFeedback === 'string' ? context.reviewFeedback : '', reviewCompletionRule(this.policy));
      check(analysis.fingerprint === evidence.fingerprint, 'staleReviewEvidence', 'Saved evidence changed after the review was assembled.');
      check(same(analysis.reviewContext, context), 'reviewDisplayMismatch', 'The displayed review summary does not match the saved case facts.');
      if (submitted.reviewDecision === 'closed') check(!analysis.closureBlockers.length, 'requiredActionsIncomplete', analysis.closureBlockers.join('\n'), 'correct');
      const items = workItems(submitted, snapshot); const pending = pendingFurtherWork(snapshot);
      if (submitted.reviewDecision === 'communication') check(!pending.some(w => ['both', 'investigate'].includes(String(w.data.action)) && !investigationFulfilled(snapshot, w)),
        'investigationFirstRequired', 'Outstanding investigation must return to A before communication-only work can proceed.', 'correct');
      const workRef = reference('WORK', { operationId }); const nextRevision = caller.incidentRevision + 1;
      const result: ReviewResult = submitted.reviewDecision === 'closed' ? { route: 'return', savedRevision: nextRevision,
        reviewerAuthorised: true, requiredActionsComplete: true, result: { incidentId: caller.incidentId, action: 'closed', authorisedReviewId: reviewId } } :
        submitted.reviewDecision === 'communication' ? { route: 'communication', savedRevision: nextRevision, reviewerAuthorised: true, workRef } :
        { route: 'return', savedRevision: nextRevision, reviewerAuthorised: true,
          result: { incidentId: caller.incidentId, action: submitted.reviewDecision, furtherWorkRef: workRef } };
      const carries = pending.filter(w => (investigationFulfilled(snapshot, w) || !['investigate', 'both'].includes(String(w.data.action)) || items.investigationActions.length) &&
        (communicationFulfilled(snapshot, w) || !['communication', 'both'].includes(String(w.data.action)) || items.communicationActions.length));
      const investigationActions = [...new Set([...carries.flatMap(w => Array.isArray(w.data.investigationActions) && !investigationFulfilled(snapshot, w) ? w.data.investigationActions as string[] : []), ...items.investigationActions])];
      const communicationActions = [...new Set([...carries.flatMap(w => Array.isArray(w.data.communicationActions) && !communicationFulfilled(snapshot, w) ? w.data.communicationActions as string[] : []), ...items.communicationActions])];
      const carriedTargets = carries.flatMap(w => Array.isArray(w.data.communicationTargetIds) && !communicationFulfilled(snapshot, w) ? w.data.communicationTargetIds as string[] : []);
      const targetIds = items.communicationTargetIds === null && !carriedTargets.length ? null : [...new Set([...(items.communicationTargetIds ?? []), ...carriedTargets])].sort();
      const authority = { reviewerId: completion.actorId, policyId: this.policy.policyId, scope: 'fictionalLocalRehearsal', groupBusinessPolicyAgreed: false };
      const records: NewRecord[] = [{ recordId: reviewId, kind: 'reviewDecision', data: json({ incidentId: caller.incidentId,
        decision: submitted.reviewDecision, reason: submitted.reviewReason, submission: submitted, reviewedRevision: caller.incidentRevision,
        savedRevision: nextRevision, reviewerId: completion.actorId, reviewerAuthorised: true, authority, policy: this.policy,
        requiredActionsComplete: analysis.closureBlockers.length === 0, fingerprint: analysis.fingerprint, reviewContext: analysis.reviewContext,
        reviewedEvidenceReferences: snapshot.records.map(r => r.recordId), operatorCompletion: completion,
        workerResult: result, status: submitted.reviewDecision === 'closed' ? 'authorisedPendingAVerification' : 'furtherWorkSaved' }),
        links: [...snapshot.records.map(r => ({ targetRecordId: r.recordId, relation: 'reviewEvidence' })),
          ...(submitted.reviewDecision === 'closed' ? [] : [{ targetRecordId: workRef, relation: 'requestsWork' }])] }];
      if (submitted.reviewDecision !== 'closed') records.push({ recordId: workRef, kind: 'furtherWork', data: json({ incidentId: caller.incidentId,
        action: submitted.reviewDecision, requestedWork: submitted.requestedWork, investigationActions, communicationActions, communicationTargetIds: targetIds,
        executionOrder: submitted.reviewDecision === 'both' ? ['investigation', 'communication'] : [submitted.reviewDecision === 'investigate' ? 'investigation' : 'communication'],
        reviewedRevision: caller.incidentRevision, savedRevision: nextRevision, sourceReviewId: reviewId, reviewerAuthorised: true, authority,
        carriedForwardWorkRefs: carries.map(w => w.recordId) }), links: [{ targetRecordId: reviewId, relation: 'authorisedBy' },
          ...carries.map(w => ({ targetRecordId: w.recordId, relation: 'supersedesWork' }))] });
      const actions = submitted.reviewDecision === 'closed' ? snapshot.incident.handover.outstandingActions.filter(a =>
        !['authorisedReview', 'customerCommunication', 'followUp', 'contactCompletionPolicy'].includes(a)) :
        [...new Set([...snapshot.incident.handover.outstandingActions, 'authorisedReview',
          ...(items.investigationActions.length ? ['investigation'] : []), ...(items.communicationActions.length ? ['customerCommunication'] : [])])];
      this.store.saveChange({ incidentId: caller.incidentId, expectedRevision: caller.incidentRevision, operationId, owner: 'B',
        changeKind: 'saveAuthorisedReview', handover: { ...snapshot.incident.handover, outstandingActions: actions }, records }, locked => {
        this.authority(caller, completion, root.bReviewSubmission);
        const lockedAnalysis = analyseReview(locked, '', reviewCompletionRule(this.policy));
        check(lockedAnalysis.fingerprint === evidence.fingerprint, 'staleReviewEvidence', 'Case, catalog or journal evidence changed before the decision could be saved.');
        if (submitted.reviewDecision === 'closed') check(!lockedAnalysis.closureBlockers.length, 'requiredActionsIncomplete', lockedAnalysis.closureBlockers.join('\n'), 'correct');
      });
      return { bReview: result };
    } catch (error) {
      const problem = issue(error);
      return { bReview: { route: error instanceof ReviewCheck ? error.route : 'recover', ...problem, feedback: problem.diagnosticMessage } };
    }
  }
}
