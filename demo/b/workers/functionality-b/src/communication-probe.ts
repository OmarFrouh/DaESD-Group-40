import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { setTimeout } from 'node:timers/promises';
import { ElementId, ProcessDefinitionId } from '@camunda8/orchestration-cluster-api';
import { createClient, PROJECT_ROOT, readConfig } from './config.js';
import { B_JOBS } from './contracts.js';
import { startCommunicationWorkers } from './communication-registry.js';
import { createDemoDatabase } from './seed-database.js';
import { CaseStore } from './storage.js';
import { concernKey } from './communication-data.js';
import type { HandoverInput } from './case-data.js';

const suffix = randomUUID().replaceAll('-', '');
const client = createClient(readConfig());
const directory = resolve(PROJECT_ROOT, '.local/step4-probes', suffix);
mkdirSync(directory, { recursive: true });
const baseline = readFileSync(resolve(PROJECT_ROOT, 'models/operational-b/BRFN_FunctionalityB.bpmn'), 'utf8');
const formNames = ['prepare-communication.form', 'follow-up-contact.form', 'authorised-review.form'];
const reports: unknown[] = [];
async function waitFor<T>(read: () => Promise<T | undefined>, description: string): Promise<T> {
  const deadline = Date.now() + 30_000;
  while (Date.now() < deadline) { const value = await read(); if (value !== undefined) return value; await setTimeout(400); }
  throw new Error(`Timed out waiting for ${description}.`);
}

for (const scenario of ['confirmed', 'undetermined', 'no-matches', 'lookup-failed', 'lookup-not-run', 'review-only', 'mixed-history']) {
  const profile = scenario === 'mixed-history' ? 'confirmed' : scenario;
  const processId = `BRFN_Step4Probe_${suffix}_${scenario.replaceAll('-', '_')}`;
  const jobTypes = Object.fromEntries(Object.keys(B_JOBS).map(task => [task, `brfn-step4-${suffix}-${scenario}-${task}`])) as Record<keyof typeof B_JOBS, string>;
  let xml = baseline.replaceAll('BRFN_FunctionalityB', processId);
  for (const task of Object.keys(B_JOBS) as (keyof typeof B_JOBS)[]) xml = xml.replaceAll(B_JOBS[task], jobTypes[task]);
  const path = resolve(directory, scenario, 'brfn-demo.sqlite'); createDemoDatabase(path, profile);
  const store = new CaseStore(path);
  const caller = JSON.parse(readFileSync(resolve(PROJECT_ROOT, `examples/functionality-b/handover-inputs/${profile}.json`), 'utf8')) as HandoverInput;
  if (scenario === 'mixed-history') {
    const resultsRef = 'FICTIONAL-PROBE-RESULTS';
    store.saveChange({ incidentId: caller.incidentId, expectedRevision: 3, owner: 'B', operationId: 'fictional-probe-prior', changeKind: 'fictionalProbeHistory',
      handover: { ...caller.handover, notificationResultsRef: resultsRef }, records: [
        { recordId: resultsRef, kind: 'notificationResults', data: { fictionalSeed: true, productId: caller.handover.productId } },
        ...(['accepted', 'failed'] as const).map((status, i) => ({ recordId: `FICTIONAL-ATTEMPT-${i}`, kind: 'notificationAttempt' as const,
          data: { fictionalSeed: true, customerId: `CUS-0${i + 1}`, orderIds: i === 0 ? ['ORD-01', 'ORD-02'] : ['ORD-03'],
            operationId: `FICTIONAL-OP-${i}`, concernKey: concernKey(caller.handover), status, reason: status === 'failed' ? 'Fictional rejected mailbox.' : null },
          links: [{ targetRecordId: resultsRef, relation: 'notificationResults' }] })),
      ] });
    caller.incidentRevision = 4; caller.handover.notificationResultsRef = resultsRef; caller.handoverMode = 'reviewOnly';
  }
  const workers = startCommunicationWorkers(client, store, jobTypes);
  let instanceKey: Parameters<typeof client.cancelProcessInstance>[0]['processInstanceKey'] | undefined;
  try {
    await client.createDeployment({ resources: [new File([xml], processId + '.bpmn', { type: 'application/xml' }),
      ...formNames.map(name => new File([readFileSync(resolve(PROJECT_ROOT, 'models/operational-b', name), 'utf8')], name, { type: 'application/json' }))] });
    const started = await client.createProcessInstance({ processDefinitionId: ProcessDefinitionId.assumeExists(processId), variables: { ...caller } });
    instanceKey = started.processInstanceKey;
    let checkpoint: unknown;
    if (scenario === 'no-matches' || scenario === 'review-only') {
      const job = await waitFor(async () => {
        const result = await client.activateJobs({ type: jobTypes.AssembleReview, worker: 'step4-checkpoint', maxJobsToActivate: 1, timeout: 10_000, requestTimeout: -1 });
        return result.jobs.find(j => j.processInstanceKey === started.processInstanceKey);
      }, `${scenario} AssembleReview checkpoint`);
      const variables = job.variables as Record<string, unknown>;
      if (scenario === 'no-matches') {
        assert.equal(variables.incidentRevision, 4);
        assert.equal((variables.bZero as Record<string, unknown>).status, 'saved');
        assert.equal(store.getIncident(caller.incidentId)?.incidentRevision, 4);
        assert.equal(store.listRecords(caller.incidentId, 'notificationAttempt').length, 0);
      } else {
        const plan = variables.bPlan as Record<string, unknown>;
        assert.equal(plan.route, 'review'); assert.equal(plan.communicationChecked, true); assert.equal(plan.communicationComplete, false);
        assert.deepEqual(plan.targets, []);
      }
      checkpoint = { elementId: 'AssembleReview', incidentRevision: variables.incidentRevision, bZero: variables.bZero ?? null,
        communicationComplete: (variables.bPlan as Record<string, unknown>).communicationComplete };
    } else {
      const elementId = scenario.startsWith('lookup-') ? 'RecoverOpenCase' : scenario === 'mixed-history' ? 'FollowUpContact' : 'PrepareCommunication';
      const task = await waitFor(async () => {
        const result = await client.searchUserTasks({ filter: { processInstanceKey: started.processInstanceKey,
          elementId: ElementId.assumeExists(elementId), state: 'CREATED' }, page: { limit: 5 } }, { consistency: { waitUpToMs: 0 } });
        return result.items[0];
      }, `${scenario} ${elementId}`);
      const fields = await waitFor(async () => {
        const result = await client.searchVariables({ filter: { processInstanceKey: started.processInstanceKey,
          scopeKey: task.elementInstanceKey }, page: { limit: 100 } }, { consistency: { waitUpToMs: 0 } });
        if (elementId === 'RecoverOpenCase') return {};
        const values = Object.fromEntries(result.items.filter(v => !v.isTruncated).map(v => [v.name, JSON.parse(v.value) as unknown]));
        return values.incidentId ? values : undefined;
      }, 'mapped native-task context');
      if (elementId === 'PrepareCommunication') {
        assert.equal(fields.recipientCount, 2); assert.equal(fields.targetOrderRefs, 'ORD-01, ORD-02, ORD-03');
        assert.equal(fields.concernStatus, scenario === 'confirmed' ? 'Confirmed concern' : 'Suspected concern');
        assert.equal(fields.messageSummary, null);
      } else if (elementId === 'FollowUpContact') {
        assert.equal(fields.recipientRef, 'CUS-02'); assert.equal(fields.priorAttemptRef, 'FICTIONAL-ATTEMPT-1');
        assert.equal(store.listRecords(caller.incidentId, 'notificationAttempt').length, 2);
      }
      checkpoint = { elementId, userTaskKey: task.userTaskKey, mappedFields: fields };
    }
    const report = { scenario, processId, processInstanceKey: started.processInstanceKey, databasePath: path, checkpoint, result: 'passed' };
    reports.push(report); console.log(JSON.stringify(report));
  } finally {
    // Only the unique process instance created above is cancelled after its
    // checkpoint. Keep its diagnostic history and isolated database as evidence.
    try { if (instanceKey) await client.cancelProcessInstance({ processInstanceKey: instanceKey }); }
    finally { try { await workers.stop(); } finally { store.close(); } }
  }
}
const reportPath = resolve(directory, 'run.json');
writeFileSync(reportPath, JSON.stringify({ scope: 'Isolated copies of B, first three handlers only. No notification send or review decision.', reports }, null, 2));
console.log(JSON.stringify({ result: 'passed', scenarios: reports.length, reportPath }));
