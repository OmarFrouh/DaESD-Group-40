import { canonicalJson } from './case-data.js';
import { assessment, buildPlan, zeroCriteriaMatch } from './communication-workers.js';
import { reference } from './communication-data.js';
import { pendingFurtherWork } from './further-work.js';
import type { CaseSnapshot } from './storage.js';
import { CONTACT_REQUIRED, type CommunicationCompletionRule } from './communication-policy.js';
import { contactFor, recipientHistory } from './communication-history.js';

export interface ReviewAnalysis {
  fingerprint: string; closureBlockers: string[]; communicationComplete: boolean;
  reviewContext: { findingsSummary: string; saleStatus: string; affectedOrderRefs: string; contactOutcomes: string;
    outstandingActionsSummary: string; priorResultsRef: string; reviewFeedback: string };
}
export function analyseReview(snapshot: CaseSnapshot, feedback = '', completionRule: CommunicationCompletionRule = CONTACT_REQUIRED): ReviewAnalysis {
  if (snapshot.schemaVersion !== 2) throw new Error('Review requires the journal-aware schema.');
  const { criteria, recipients } = assessment(snapshot);
  // Validate the history independently of process booleans or submitted text.
  const planned = buildPlan(snapshot, completionRule); const h = snapshot.incident.handover;
  for (const work of snapshot.records.filter(r => r.kind === 'furtherWork')) {
    if (typeof work.data.action !== 'string' || !['communication', 'investigate', 'both'].includes(work.data.action) ||
        !Array.isArray(work.data.investigationActions) || !Array.isArray(work.data.communicationActions) ||
        ![...work.data.investigationActions, ...work.data.communicationActions].every(a => typeof a === 'string' && a.trim())) throw new Error('Further-work records are incomplete.');
  }
  const investigation = snapshot.records.filter(r => r.kind === 'investigation').at(-1);
  if (!snapshot.records.some(r => r.kind === 'report') || !investigation ||
    investigation.data.riskFinding !== h.riskFinding || investigation.data.findings !== h.findings) throw new Error('The report/current investigation evidence is incomplete.');
  const unrecordedJournal = snapshot.journal.filter(j => j.state !== 'terminal' || !snapshot.records.some(r =>
    r.kind === 'notificationAttempt' && r.data.operationId === j.operationId && r.data.status === j.result?.outcome && r.data.timestamp === j.result?.timestamp));
  const pendingBatches = snapshot.records.filter(r => r.kind === 'notificationResults' && r.data.stage === 'pendingSend' &&
    !snapshot.records.some(f => f.kind === 'notificationResults' && f.data.stage === 'sendComplete' && f.data.batchRef === r.recordId));
  if (unrecordedJournal.length || pendingBatches.length) throw new Error('Notification work or journal acceptance still needs reconciliation.');
  const blockers: string[] = [];
  if (h.riskFinding !== 'confirmed') blockers.push(h.riskFinding === 'noRisk' ? 'Cleared-finding closure policy is not agreed.' : 'Investigation has not confirmed the finding.');
  if (h.saleStatus !== 'suspended' || !snapshot.records.some(r => r.kind === 'containment' && r.data.productId === h.productId && r.data.action === 'suspended')) {
    blockers.push('The confirmed-case rehearsal requires a saved suspension matching the actual listing.');
  }
  let communicationComplete = true;
  if (!recipients.length) {
    communicationComplete = snapshot.records.some(r => r.kind === 'notificationResults' && r.data.assessmentType === 'zeroRecipients' &&
      zeroCriteriaMatch(r.data.criteria, criteria));
    if (!communicationComplete) blockers.push('The successful zero-recipient assessment has not been saved.');
  } else {
    communicationComplete = planned.communicationComplete;
    if (completionRule === CONTACT_REQUIRED) for (const recipient of recipients) for (const link of recipient.orderLinks) {
      const latest = recipientHistory(snapshot, recipient.customerId, criteria.concernKey).filter(a =>
        Array.isArray(a.data.orderIds) && a.data.orderIds.includes(link.orderId)).at(-1);
      if (!latest || !contactFor(snapshot, latest, link.orderId)) blockers.push(`Saved contact evidence is required for ${recipient.customerId}/${link.orderId}.`);
    }
    if (planned.scopeDecisionRequired) blockers.push(`A separate recipient-scope decision is required for ${planned.scopeDecisionRequired.customerIds.join(', ')}; orders ${planned.scopeDecisionRequired.orderIds.join(', ')}.`);
    if (!communicationComplete) blockers.push(completionRule === CONTACT_REQUIRED ?
      'Saved contact evidence is required for every affected order; sending and follow-up must be complete.' :
      'Sending is incomplete or failed notices have unresolved follow-up. Accepted sending does not verify delivery or contact.');
  }
  for (const action of h.outstandingActions) {
    if (action === 'authorisedReview') continue;
    if (communicationComplete && ['customerCommunication', 'contactCompletionPolicy', 'followUp', 'recipientScopeDecision'].includes(action)) continue;
    blockers.push(`Outstanding action: ${action}.`);
  }
  for (const work of pendingFurtherWork(snapshot)) blockers.push(`Further work remains: ${work.recordId}.`);
  const attempts = snapshot.records.filter(r => r.kind === 'notificationAttempt');
  const outcomes = attempts.map(r => `${r.recordId}: ${r.data.customerId}; orders ${Array.isArray(r.data.orderIds) ? r.data.orderIds.join(', ') : '?'}; provider ${r.data.status} (not proof of contact).`);
  for (const f of snapshot.records.filter(r => r.kind === 'followUp' && r.data.followUpOutcome)) outcomes.push(`${f.recordId}: ${f.data.customerId}; follow-up ${f.data.followUpOutcome}; evidence ${f.data.followUpEvidenceRef ?? 'none'}.`);
  const outstanding = [...new Set(blockers)];
  return { fingerprint: reference('REVIEW-EVIDENCE', snapshot), closureBlockers: outstanding, communicationComplete,
    reviewContext: { findingsSummary: `${h.riskFinding}: ${h.findings}\nUncertainties: ${h.uncertainties.join('; ') || 'None recorded'}\nContainment: ${snapshot.records.filter(r => r.kind === 'containment').map(r => `${r.recordId} (${r.data.action})`).join('; ') || 'None recorded'}`,
      saleStatus: snapshot.product!.saleStatus, affectedOrderRefs: recipients.flatMap(r => r.orderLinks.map(l => l.orderId)).join(', ') || 'No matching purchases (saved lookup).',
      contactOutcomes: outcomes.join('\n') || 'No notification attempts recorded.',
      outstandingActionsSummary: outstanding.join('\n') || (completionRule === CONTACT_REQUIRED ? 'Required work complete; authorised review is due.' :
        'Required sending/follow-up work complete under the accepted-sending demo rule; delivery/contact are unverified unless separately evidenced. Authorised review is due.'),
      priorResultsRef: h.notificationResultsRef ?? planned.zeroAssessmentRef ?? 'None', reviewFeedback: feedback } };
}
