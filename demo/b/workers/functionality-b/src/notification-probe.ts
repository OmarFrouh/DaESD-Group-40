import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { setTimeout } from 'node:timers/promises';
import { ElementId, ProcessDefinitionId, type ProcessInstanceKey } from '@camunda8/orchestration-cluster-api';
import { createClient, PROJECT_ROOT, readConfig } from './config.js';
import { B_JOBS } from './contracts.js';
import { CaseStore, openDatabase } from './storage.js';
import { createDemoDatabase } from './seed-database.js';
import { NotificationAdapter, type SimulationControl } from './notification-adapter.js';
import { parseDemoPolicy } from './notification-policy.js';
import { startNotificationWorkers } from './notification-registry.js';
import type { HandoverInput } from './case-data.js';

const config = readConfig(); const client = createClient(config);
const policy = parseDemoPolicy(JSON.parse(readFileSync(resolve(PROJECT_ROOT, 'runtime/notification-demo.json'), 'utf8')));
const runId = randomUUID().replaceAll('-', ''); const directory = resolve(PROJECT_ROOT, '.local/step5-probes', runId);
mkdirSync(directory, { recursive: true });
const reports: unknown[] = [];
async function waitFor<T>(read: () => Promise<T | undefined>, label: string): Promise<T> {
  const deadline = Date.now() + 40_000;
  while (Date.now() < deadline) { const result = await read(); if (result !== undefined) return result; await setTimeout(400); }
  throw new Error('Timeout: ' + label);
}
async function task(processInstanceKey: ProcessInstanceKey, elementId: string, completed: string[] = []) {
  return waitFor(async () => (await client.searchUserTasks({ filter: { processInstanceKey,
    elementId: ElementId.assumeExists(elementId), state: 'CREATED' }, page: { limit: 100 } }, { consistency: { waitUpToMs: 0 } }))
    .items.find(item => !completed.includes(item.userTaskKey)), elementId);
}
async function complete(t: Awaited<ReturnType<typeof task>>, variables: Record<string, unknown>) {
  await client.assignUserTask({ userTaskKey: t.userTaskKey, assignee: config.username });
  await client.completeUserTask({ userTaskKey: t.userTaskKey, variables });
}
const scenarios = ['accept-all', 'mixed', 'two-failures', 'unavailable-second', 'interrupt-first', 'unknown-first', 'suspected'];
const selected = process.env.BRFN_PROBE_SCENARIOS?.split(',') ?? scenarios;
assert.ok(selected.length && selected.every(s => scenarios.includes(s)), 'Unknown diagnostic scenario');
for (const scenario of selected) {
  const profile = scenario === 'suspected' ? 'undetermined' : 'confirmed';
  const processId = `BRFN_Step5Probe_${runId}_${scenario.replaceAll('-', '_')}`;
  const jobTypes = Object.fromEntries(Object.keys(B_JOBS).map(name => [name, `brfn-step5-${runId}-${scenario}-${name}`])) as Record<keyof typeof B_JOBS, string>;
  let xml = readFileSync(resolve(PROJECT_ROOT, 'models/operational-b/BRFN_FunctionalityB.bpmn'), 'utf8').replaceAll('BRFN_FunctionalityB', processId);
  for (const name of Object.keys(B_JOBS) as (keyof typeof B_JOBS)[]) xml = xml.replaceAll(B_JOBS[name], jobTypes[name]);
  const databasePath = resolve(directory, scenario, 'brfn-demo.sqlite'); createDemoDatabase(databasePath, profile);
  const store = new CaseStore(databasePath); const adapter = new NotificationAdapter(databasePath);
  const controls: Partial<Record<string, SimulationControl>> = scenario === 'mixed' ? { 'CUS-02': 'failed' } : scenario === 'two-failures' ? { 'CUS-01': 'failed', 'CUS-02': 'failed' } :
    scenario === 'unavailable-second' ? { 'CUS-02': 'serviceUnavailable' } : scenario === 'interrupt-first' ? { 'CUS-01': 'interruptAfterCommit' } : scenario === 'unknown-first' ? { 'CUS-01': 'acceptanceUnknown' } : {};
  const workers = startNotificationWorkers(client, config, store, adapter, policy, controls, jobTypes);
  const caller = JSON.parse(readFileSync(resolve(PROJECT_ROOT, `examples/functionality-b/handover-inputs/${profile}.json`), 'utf8')) as HandoverInput;
  let instance: ProcessInstanceKey | undefined;
  const completedTaskKeys: string[] = [];
  try {
    await client.createDeployment({ resources: [new File([xml], processId + '.bpmn', { type: 'application/xml' }),
      ...['prepare-communication.form', 'follow-up-contact.form', 'authorised-review.form'].map(name =>
        new File([readFileSync(resolve(PROJECT_ROOT, 'models/operational-b', name), 'utf8')], name, { type: 'application/json' }))] });
    const started = await client.createProcessInstance({ processDefinitionId: ProcessDefinitionId.assumeExists(processId), variables: { ...caller } });
    instance = started.processInstanceKey;
    const draft = { messageSummary: scenario === 'suspected' ? 'This fictional concern is not yet confirmed; please keep the product aside.' :
      'Please keep this fictional product aside and follow the operator instructions. '.repeat(scenario === 'accept-all' ? 12 : 1).trim(), notificationChannel: 'email' };
    const prepared = await task(instance, 'PrepareCommunication'); completedTaskKeys.push(prepared.userTaskKey); await complete(prepared, draft);
    let recoveryEvidence: unknown = null;
    if (['unavailable-second', 'interrupt-first', 'unknown-first'].includes(scenario)) {
      const recovery = await task(instance, 'RecoverOpenCase');
      const db = openDatabase(databasePath, true);
      try { recoveryEvidence = { caseRevision: store.getIncident(caller.incidentId)?.incidentRevision,
        businessAttempts: store.listRecords(caller.incidentId, 'notificationAttempt').length,
        operations: db.prepare('SELECT operation_id, state, result_json FROM notification_operations').all() }; }
      finally { db.close(); }
      assert.equal(store.listRecords(caller.incidentId, 'notificationAttempt').length, scenario === 'unavailable-second' ? 1 : 0);
      if (scenario === 'unknown-first') {
        const unknown = adapter.unresolved(caller.incidentId); assert.equal(unknown.length, 1);
        adapter.reconcile(unknown[0]!, 'accepted', { explanation: 'Explicit fictional simulator resolution performed by this diagnostic harness.' });
      }
      for (const key of Object.keys(controls)) controls[key] = 'accepted';
      completedTaskKeys.push(recovery.userTaskKey); await complete(recovery, {});
      const reprepare = await task(instance, 'PrepareCommunication', completedTaskKeys); completedTaskKeys.push(reprepare.userTaskKey); await complete(reprepare, draft);
    }
    if (scenario === 'mixed' || scenario === 'two-failures') {
      for (let i = 0; i < (scenario === 'two-failures' ? 2 : 1); i++) {
        const follow = await task(instance, 'FollowUpContact', completedTaskKeys); completedTaskKeys.push(follow.userTaskKey);
        const vars: { items: { name: string; value: string }[] } = await client.searchVariables({ filter: { processInstanceKey: instance, scopeKey: follow.elementInstanceKey }, page: { limit: 100 } }, { consistency: { waitUpToMs: 0 } });
        const recipient = vars.items.find(v => v.name === 'recipientRef');
        assert.equal(recipient && JSON.parse(recipient.value), scenario === 'mixed' ? 'CUS-02' : `CUS-0${i + 1}`);
        await complete(follow, { followUpAction: i === 0 && scenario === 'two-failures' ? 'escalate' : 'manualContact',
          followUpOutcome: i === 0 && scenario === 'two-failures' ? 'pending' : 'noContact',
          followUpReason: 'Fictional follow-up remains unresolved; this is not successful contact.', followUpEvidenceRef: null });
      }
    }
    const checkpoint = await waitFor(async () => (await client.activateJobs({ type: jobTypes.AssembleReview,
      worker: 'step5-checkpoint', maxJobsToActivate: 1, timeout: 10_000, requestTimeout: -1 })).jobs.find(j => j.processInstanceKey === instance), 'AssembleReview checkpoint');
    const expectedRevision = scenario === 'mixed' ? 8 : scenario === 'two-failures' ? 9 : 7;
    assert.equal(checkpoint.variables.incidentRevision, expectedRevision);
    const snapshot = store.readCase(caller.incidentId)!;
    assert.equal(snapshot.incident.incidentRevision, expectedRevision); assert.equal(snapshot.incident.state, 'open');
    const attempts = snapshot.records.filter(r => r.kind === 'notificationAttempt'); assert.equal(attempts.length, 2);
    assert.ok(attempts.every(r => (r.data.operatorCompletion as unknown as Record<string, unknown>).actorId === config.username));
    const db = openDatabase(databasePath, true);
    let journal;
    try { journal = db.prepare('SELECT operation_id, state, result_json FROM notification_operations ORDER BY operation_id').all();
      assert.equal(journal.length, 2); assert.ok(journal.every(r => r.state === 'terminal'));
      assert.deepEqual(db.prepare('PRAGMA foreign_key_check').all(), []); } finally { db.close(); }
    const report = { scenario, processId, processInstanceKey: instance, databasePath, completedTaskKeys, recoveryEvidence,
      checkpoint: 'AssembleReview (review workers not started)', incidentRevision: expectedRevision,
      attempts: attempts.map(r => ({ recordId: r.recordId, customerId: r.data.customerId, orderIds: r.data.orderIds, status: r.data.status,
        timestamp: r.data.timestamp, providerReference: r.data.providerReference, operatorCompletion: r.data.operatorCompletion })),
      followUps: snapshot.records.filter(r => r.kind === 'followUp').map(r => ({ recordId: r.recordId, outcome: r.data.followUpOutcome,
        operatorCompletion: r.data.operatorCompletion })), outstandingActions: snapshot.incident.handover.outstandingActions,
      journal, result: 'passed' };
    reports.push(report); console.log(JSON.stringify({ scenario, processInstanceKey: instance, incidentRevision: expectedRevision, result: 'passed' }));
  } finally {
    try { if (instance) await client.cancelProcessInstance({ processInstanceKey: instance }); }
    finally { try { await workers.stop(); } finally { adapter.close(); store.close(); } }
  }
}
const reportPath = resolve(directory, 'run.json');
writeFileSync(reportPath, JSON.stringify({ scope: 'Controlled notification simulator and five handlers. No real messages or review decisions.', runId, policy, reports }, null, 2));
console.log(JSON.stringify({ result: 'passed', scenarios: reports.length, reportPath }));
