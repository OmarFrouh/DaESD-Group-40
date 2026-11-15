import type { CaseSnapshot, StoredRecord } from './storage.js';
import { activeCommunicationWork, workSuperseded } from './further-work.js';

// Resolve evidence per order and against the exact attempted concern. A provider
// accepting a message does not manufacture delivery or contact evidence.
export function contactFor(snapshot: CaseSnapshot, attempt: StoredRecord, orderId: string): boolean {
  const follow = snapshot.records.filter(f => f.kind === 'followUp' &&
    snapshot.links.some(l => l.sourceRecordId === f.recordId && l.targetRecordId === attempt.recordId && l.relation === 'priorAttempt')).at(-1);
  return !!follow && follow.data.followUpOutcome === 'contactEvidenced' &&
    typeof follow.data.followUpAction === 'string' && ['manualContact', 'alternateContact'].includes(follow.data.followUpAction) &&
    follow.data.customerId === attempt.data.customerId &&
    snapshot.records.some(e => e.recordId === follow.data.followUpEvidenceRef && ['evidence', 'followUp'].includes(e.kind) &&
      e.data.evidenceType === 'customerContact' && e.data.customerId === attempt.data.customerId && e.data.concernKey === attempt.data.concernKey &&
      Array.isArray(e.data.orderIds) && e.data.orderIds.every(id => typeof id === 'string') && e.data.orderIds.includes(orderId) &&
      snapshot.links.some(l => l.sourceRecordId === follow.recordId && l.targetRecordId === e.recordId && l.relation === 'contactEvidence'));
}

export function repeatScope(snapshot: CaseSnapshot) {
  // Retain scope after sending fulfils the request; otherwise a subsequent plan
  // would again treat excluded recipients as missing the changed concern.
  const work = activeCommunicationWork(snapshot) ?? snapshot.records.filter(r => r.kind === 'furtherWork' &&
    !workSuperseded(snapshot, r) && ['communication', 'both'].includes(String(r.data.action))).at(-1);
  if (!work || work.data.communicationTargetIds === null || work.data.communicationTargetIds === undefined) return undefined;
  if (!Array.isArray(work.data.communicationTargetIds) || !work.data.communicationTargetIds.length ||
      !work.data.communicationTargetIds.every(id => typeof id === 'string' && id.trim())) throw new Error('Invalid saved recipient scope.');
  const review = snapshot.records.find(r => r.recordId === work.data.sourceReviewId && r.kind === 'reviewDecision' && r.data.reviewerAuthorised === true);
  if (!review || review.owner !== 'B' || review.revision !== work.revision || review.data.decision !== work.data.action ||
      !Array.isArray(review.data.reviewedEvidenceReferences) || !review.data.reviewedEvidenceReferences.every(id => typeof id === 'string') ||
      !snapshot.links.some(l => l.sourceRecordId === work.recordId && l.targetRecordId === review.recordId && l.relation === 'authorisedBy') ||
      !snapshot.links.some(l => l.sourceRecordId === review.recordId && l.targetRecordId === work.recordId && l.relation === 'requestsWork')) {
    throw new Error('Scoped communication requires its saved authorised review and exact work links.');
  }
  const baseline = snapshot.records.filter(r => r.kind === 'lookup' && r.revision < work.revision).at(-1);
  if (!baseline || baseline.data.productId !== snapshot.incident.handover.productId || !Array.isArray(baseline.data.orderLinks)) {
    throw new Error('The scoped request does not cover this product/lookup.');
  }
  const orderIds = baseline.data.orderLinks.map(l => {
    if (!l || typeof l !== 'object' || Array.isArray(l) || typeof l.orderId !== 'string') throw new Error('Invalid baseline order scope.');
    return l.orderId;
  });
  return { work, targetIds: work.data.communicationTargetIds as string[], orderIds,
    retainedAttemptRefs: review.data.reviewedEvidenceReferences as string[] };
}

export function attemptForWork(snapshot: CaseSnapshot, attempt: StoredRecord, work: StoredRecord): boolean {
  return attempt.revision > work.revision && snapshot.links.some(l => l.sourceRecordId === attempt.recordId && l.relation === 'notificationResults' &&
    snapshot.records.some(r => r.recordId === l.targetRecordId && r.kind === 'notificationResults' &&
      (r.data.criteria as Record<string, unknown> | null)?.workRequestRef === work.recordId));
}

export function recipientHistory(snapshot: CaseSnapshot, customerId: string, concernKey: string): StoredRecord[] {
  const scope = repeatScope(snapshot);
  return snapshot.records.filter(r => r.kind === 'notificationAttempt' && r.data.customerId === customerId &&
    (r.data.concernKey === concernKey || (scope && !scope.targetIds.includes(customerId) && scope.retainedAttemptRefs.includes(r.recordId))));
}

export function communicationActions(actions: string[], complete: boolean, followUp: boolean, contactRequired: boolean): string[] {
  const remaining = actions.filter(a => !['customerCommunication', 'followUp', 'contactCompletionPolicy', 'recipientScopeDecision'].includes(a));
  return [...new Set([...remaining, ...(!complete ? ['customerCommunication'] : []), ...(followUp ? ['followUp'] : []),
    ...(!complete && contactRequired ? ['contactCompletionPolicy'] : [])])];
}
