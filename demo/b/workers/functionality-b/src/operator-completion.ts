import { setTimeout } from 'node:timers/promises';
import { ElementId, ElementInstanceKey, ProcessInstanceKey } from '@camunda8/orchestration-cluster-api';
import { canonicalJson, type JsonObject } from './case-data.js';
import { createClient, type LocalConfig } from './config.js';
import { CompletionEvidencePending, readTrustedCompletion } from './reviewer-evidence.js';

export interface OperatorCompletion {
  actorId: string; auditLogKey: string; timestamp: string;
  processInstanceKey: string; elementInstanceKey: string; userTaskKey: string;
  elementId: 'PrepareCommunication' | 'FollowUpContact' | 'AuthorisedReview';
  incidentId: string; incidentRevision: number; submission: JsonObject;
  recipientRef?: string; priorAttemptRef?: string;
  reviewContext?: JsonObject;
}

export function completionEvidenceRetry(error: unknown, retries: number) {
  if (!(error instanceof CompletionEvidencePending) || retries <= 1) return undefined;
  return { retries: retries - 1, retryBackOff: 1_000, errorMessage: error.message };
}

// The supplied B is sequential. Select the latest completed matching native task,
// reject tied occurrences, then verify its retained local submission and exact
// completion audit scope. No identity is taken from job/Form variables.
export async function readOperatorCompletion(config: LocalConfig, processInstanceKey: string,
  elementId: OperatorCompletion['elementId'], expectedSubmission: unknown,
  serviceElementInstanceKey: string, expectedCase: { incidentId: string; incidentRevision: number }): Promise<OperatorCompletion> {
  const client = createClient(config); const deadline = Date.now() + 15_000;
  while (Date.now() < deadline) {
    // Wait until the current service occurrence is indexed before selecting its
    // preceding native task in this sequential model. Never reuse an unrelated
    // process or an already completed/terminated service occurrence.
    let service;
    try {
      service = await client.getElementInstance({ elementInstanceKey: ElementInstanceKey.assumeExists(serviceElementInstanceKey) },
        { consistency: { waitUpToMs: 0 } });
    } catch (error) {
      if (!error || typeof error !== 'object' || !('status' in error) || error.status !== 404) throw error;
      await setTimeout(300);
      continue;
    }
    if (service.processInstanceKey !== processInstanceKey || service.state !== 'ACTIVE' ||
        service.elementId !== ({ PrepareCommunication: 'SendAndRecord', FollowUpContact: 'RecordFollowUp', AuthorisedReview: 'ValidateAndSaveReview' }[elementId])) throw new Error('Operator completion is not correlated to the current service occurrence.');
    const page = await client.searchUserTasks({ filter: { processInstanceKey: ProcessInstanceKey.assumeExists(processInstanceKey),
      elementId: ElementId.assumeExists(elementId), state: 'COMPLETED' }, sort: [{ field: 'completionDate', order: 'DESC' }], page: { limit: 2 } },
      { consistency: { waitUpToMs: 0 } });
    const task = page.items[0];
    if (!task) { await setTimeout(300); continue; }
    if (!task.completionDate || page.items[1]?.completionDate === task.completionDate) throw new Error('The current operator task completion is ambiguous.');
    const values = await client.searchVariables({ filter: { processInstanceKey: task.processInstanceKey, scopeKey: task.elementInstanceKey }, page: { limit: 100 } },
      { consistency: { waitUpToMs: 0 } });
    const fields: Record<string, unknown> = {};
    for (const variable of values.items) {
      const value = variable.isTruncated ? await client.getVariable({ variableKey: variable.variableKey }, { consistency: { waitUpToMs: 0 } }) : variable;
      fields[variable.name] = JSON.parse(value.value);
    }
    const names = elementId === 'PrepareCommunication' ? ['messageSummary', 'notificationChannel'] : elementId === 'FollowUpContact' ?
      ['followUpAction', 'followUpOutcome', 'followUpReason', 'followUpEvidenceRef'] : ['reviewDecision', 'reviewReason', 'requestedWork'];
    if (!names.every(name => Object.hasOwn(fields, name))) { await setTimeout(300); continue; }
    const submission = Object.fromEntries(names.map(name => [name, fields[name]])) as JsonObject;
    if (canonicalJson(submission) !== canonicalJson(expectedSubmission) || fields.incidentId !== expectedCase.incidentId ||
        fields.incidentRevision !== expectedCase.incidentRevision) { await setTimeout(300); continue; }
    if (Date.parse(task.completionDate) > Date.parse(service.startDate)) throw new Error('Operator completion is later than this service occurrence.');
    if (typeof fields.incidentId !== 'string' || !Number.isSafeInteger(fields.incidentRevision)) throw new Error('Missing native task case context.');
    try {
      const completion = await readTrustedCompletion(config, { processInstanceKey: task.processInstanceKey,
        elementInstanceKey: task.elementInstanceKey, userTaskKey: task.userTaskKey });
      return { ...completion, elementId, incidentId: fields.incidentId, incidentRevision: fields.incidentRevision as number, submission,
        ...(typeof fields.recipientRef === 'string' ? { recipientRef: fields.recipientRef } : {}),
        ...(typeof fields.priorAttemptRef === 'string' ? { priorAttemptRef: fields.priorAttemptRef } : {}),
        ...(elementId === 'AuthorisedReview' ? { reviewContext: Object.fromEntries(['findingsSummary', 'saleStatus', 'affectedOrderRefs',
          'contactOutcomes', 'outstandingActionsSummary', 'priorResultsRef', 'reviewFeedback'].map(name => [name, fields[name]])) as JsonObject } : {}) };
    } catch (error) {
      if (!(error instanceof CompletionEvidencePending)) throw error;
      await setTimeout(300);
    }
  }
  throw new CompletionEvidencePending('The current operator completion evidence is not yet available.');
}
