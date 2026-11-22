import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { PROJECT_ROOT } from './config.js';
import { ACCEPTED_SENDING, CONTACT_REQUIRED, type CommunicationCompletionRule } from './communication-policy.js';
import type { DemoPolicy } from './notification-policy.js';

export interface ReviewPolicy {
  policyId: 'local-review-rehearsal-v1' | 'local-review-accepted-demo-v1'; simulationOnly: true; reviewerIds: string[];
  closureRule: 'confirmedSuspendedWithContactEvidenceOrSavedZero' | 'confirmedSuspendedWithAcceptedSendingOrSavedZero'; groupBusinessPolicyAgreed: false; caseClosureOwner: 'A';
}
export function parseReviewPolicy(value: unknown): ReviewPolicy {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('An explicit review policy is required.');
  const p = value as Partial<ReviewPolicy>;
  const completionPair = (p.policyId === 'local-review-rehearsal-v1' && p.closureRule === 'confirmedSuspendedWithContactEvidenceOrSavedZero') ||
    (p.policyId === 'local-review-accepted-demo-v1' && p.closureRule === 'confirmedSuspendedWithAcceptedSendingOrSavedZero');
  if (!completionPair || p.simulationOnly !== true || p.groupBusinessPolicyAgreed !== false || p.caseClosureOwner !== 'A' ||
      !Array.isArray(p.reviewerIds) || !p.reviewerIds.length ||
      ![...p.reviewerIds].every(id => typeof id === 'string' && id.trim() && id !== '*')) throw new Error('Unsupported local rehearsal review policy.');
  return structuredClone(p) as ReviewPolicy;
}
export function reviewCompletionRule(policy: ReviewPolicy): CommunicationCompletionRule {
  return policy.closureRule === 'confirmedSuspendedWithAcceptedSendingOrSavedZero' ? ACCEPTED_SENDING : CONTACT_REQUIRED;
}
export function assertMatchingPolicies(notification: DemoPolicy, review: ReviewPolicy): void {
  if (notification.contactCompletion !== reviewCompletionRule(review)) throw new Error('Notification and review completion policies must match.');
}
export function readReviewPolicy(env: NodeJS.ProcessEnv = process.env): ReviewPolicy {
  if (!env.BRFN_REVIEW_POLICY_PATH?.trim()) throw new Error('Set BRFN_REVIEW_POLICY_PATH explicitly before enabling review workers.');
  return parseReviewPolicy(JSON.parse(readFileSync(resolve(PROJECT_ROOT, env.BRFN_REVIEW_POLICY_PATH), 'utf8')));
}
