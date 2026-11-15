import type { CaseSnapshot, StoredRecord } from './storage.js';

export function workSuperseded(snapshot: CaseSnapshot, work: StoredRecord): boolean {
  return snapshot.records.some(r => r.kind === 'furtherWork' && r.revision > work.revision &&
    Array.isArray(r.data.carriedForwardWorkRefs) && r.data.carriedForwardWorkRefs.includes(work.recordId) &&
    snapshot.links.some(l => l.sourceRecordId === r.recordId && l.targetRecordId === work.recordId && l.relation === 'supersedesWork'));
}

export function investigationFulfilled(snapshot: CaseSnapshot, work: StoredRecord): boolean {
  return snapshot.records.some(r => r.kind === 'investigation' && r.owner === 'A' && r.revision > work.revision &&
    ['confirmed', 'noRisk', 'undetermined'].includes(String(r.data.riskFinding)) && typeof r.data.findings === 'string' &&
    snapshot.links.some(l => l.sourceRecordId === r.recordId && l.targetRecordId === work.recordId && l.relation === 'fulfilsWork'));
}
export function communicationFulfilled(snapshot: CaseSnapshot, work: StoredRecord): boolean {
  return snapshot.records.some(r => r.kind === 'notificationResults' && r.revision > work.revision &&
    ((r.data.stage === 'sendComplete' && r.data.workRequestRef === work.recordId) || r.data.completedWorkRef === work.recordId ||
      (r.data.assessmentType === 'zeroRecipients' && (r.data.criteria as Record<string, unknown> | null)?.workRequestRef === work.recordId)));
}
export function pendingFurtherWork(snapshot: CaseSnapshot): StoredRecord[] {
  return snapshot.records.filter(r => r.kind === 'furtherWork' && !workSuperseded(snapshot, r) &&
    (typeof r.data.action !== 'string' || !['investigate', 'both', 'communication'].includes(r.data.action) ||
    ((['investigate', 'both'].includes(String(r.data.action)) && !investigationFulfilled(snapshot, r)) ||
     (['communication', 'both'].includes(String(r.data.action)) && !communicationFulfilled(snapshot, r)))));
}
export function activeCommunicationWork(snapshot: CaseSnapshot): StoredRecord | undefined {
  return snapshot.records.find(r => r.kind === 'furtherWork' && !workSuperseded(snapshot, r) && ['communication', 'both'].includes(String(r.data.action)) && !communicationFulfilled(snapshot, r));
}
