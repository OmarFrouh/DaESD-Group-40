import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { PROJECT_ROOT } from './config.js';
import type { SimulationControl } from './notification-adapter.js';
import { ACCEPTED_SENDING, CONTACT_REQUIRED, type CommunicationCompletionRule } from './communication-policy.js';

export interface DemoPolicy {
  policyId: 'local-notification-rehearsal-v1' | 'local-notification-accepted-demo-v1'; simulationOnly: true; operatorIds: string[];
  messageApproval: 'operatorPreparationForLocalSimulation'; contactCompletion: CommunicationCompletionRule;
  unresolvedFollowUp: 'reviewWithWorkOutstanding'; groupBusinessPolicyAgreed: false;
}
export function parseDemoPolicy(value: unknown): DemoPolicy {
  if (!value || typeof value !== 'object') throw new Error('An explicit local notification policy is required.');
  const p = value as Partial<DemoPolicy>;
  const completionPair = (p.policyId === 'local-notification-rehearsal-v1' && p.contactCompletion === CONTACT_REQUIRED) ||
    (p.policyId === 'local-notification-accepted-demo-v1' && p.contactCompletion === ACCEPTED_SENDING);
  if (!completionPair || p.simulationOnly !== true || !Array.isArray(p.operatorIds) || !p.operatorIds.length ||
      ![...p.operatorIds].every(id => typeof id === 'string' && id.trim() && id !== '*') || p.messageApproval !== 'operatorPreparationForLocalSimulation' ||
      p.unresolvedFollowUp !== 'reviewWithWorkOutstanding' || p.groupBusinessPolicyAgreed !== false) {
    throw new Error('Unsupported policy. This implementation is a controlled rehearsal, not agreed business permissions.');
  }
  return structuredClone(p) as DemoPolicy;
}
export function readDemoPolicy(env: NodeJS.ProcessEnv = process.env): DemoPolicy {
  if (!env.BRFN_NOTIFICATION_POLICY_PATH?.trim()) throw new Error('Set BRFN_NOTIFICATION_POLICY_PATH explicitly to enable the local simulator.');
  return parseDemoPolicy(JSON.parse(readFileSync(resolve(PROJECT_ROOT, env.BRFN_NOTIFICATION_POLICY_PATH), 'utf8')));
}
export function readSimulationControls(env: NodeJS.ProcessEnv = process.env): Partial<Record<string, SimulationControl>> {
  switch (env.BRFN_NOTIFICATION_SCENARIO ?? 'accept-all') {
    case 'accept-all': return {};
    case 'mixed': return { 'CUS-02': 'failed' };
    case 'unavailable-second': return { 'CUS-02': 'serviceUnavailable' };
    case 'interrupt-first': return { 'CUS-01': 'interruptAfterCommit' };
    case 'unknown-first': return { 'CUS-01': 'acceptanceUnknown' };
    default: throw new Error('Unsupported local notification scenario.');
  }
}
