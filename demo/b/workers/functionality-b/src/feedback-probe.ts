// Isolated native-engine checks for the 14 November feedback fixes. Uses an A
// record stub on revisit; never substitutes for the group's actual A/B rerun.
import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { setTimeout } from 'node:timers/promises';
import { ElementId, ProcessDefinitionId, type ProcessInstanceKey, type ScopeKey } from '@camunda8/orchestration-cluster-api';
import { createClient, PROJECT_ROOT, readConfig } from './config.js';
import { B_JOBS } from './contracts.js';
import { CaseStore } from './storage.js';
import { createDemoDatabase } from './seed-database.js';
import { NotificationAdapter } from './notification-adapter.js';
import { parseDemoPolicy } from './notification-policy.js';
import { parseReviewPolicy } from './review-policy.js';
import { startAllWorkers } from './review-registry.js';

const config = readConfig(); const client = createClient(config);
const notificationPolicy = parseDemoPolicy(JSON.parse(readFileSync(resolve(PROJECT_ROOT, 'runtime/notification-accepted-demo.json'), 'utf8')));
const reviewPolicy = parseReviewPolicy(JSON.parse(readFileSync(resolve(PROJECT_ROOT, 'runtime/review-accepted-demo.json'), 'utf8')));
const runId = randomUUID().replaceAll('-', ''); const directory = resolve(PROJECT_ROOT, '.local/feedback-probes', runId);
mkdirSync(directory, { recursive: true }); const reports: unknown[] = [];
async function waitFor<T>(read: () => Promise<T | undefined>, label: string): Promise<T> {
  const deadline = Date.now() + 40_000;
  while (Date.now() < deadline) { const value = await read(); if (value !== undefined) return value; await setTimeout(400); }
  throw new Error('Timeout: ' + label);
}
async function task(instance: ProcessInstanceKey, elementId: string, completed: string[]) {
  return waitFor(async () => (await client.searchUserTasks({ filter: { processInstanceKey: instance, elementId: ElementId.assumeExists(elementId), state: 'CREATED' },
    page: { limit: 100 } }, { consistency: { waitUpToMs: 0 } })).items.find(t => !completed.includes(t.userTaskKey)), elementId);
}
async function values(instance: ProcessInstanceKey, scope: ScopeKey) {
  const found = await client.searchVariables({ filter: { processInstanceKey: instance, scopeKey: scope }, page: { limit: 100 } }, { consistency: { waitUpToMs: 0 } });
  const fields: Record<string, unknown> = {};
  for (const v of found.items) {
    const full = v.isTruncated ? await client.getVariable({ variableKey: v.variableKey }, { consistency: { waitUpToMs: 0 } }) : v;
    fields[v.name] = JSON.parse(full.value);
  }
  return fields;
}
async function complete(t: Awaited<ReturnType<typeof task>>, variables: Record<string, unknown>, completed: string[]) {
  await client.assignUserTask({ userTaskKey: t.userTaskKey, assignee: config.username });
  await client.completeUserTask({ userTaskKey: t.userTaskKey, variables }); completed.push(t.userTaskKey);
}
async function outcome(instance: ProcessInstanceKey, action: string) {
  return waitFor(async () => {
    const state = await client.getProcessInstance({ processInstanceKey: instance }, { consistency: { waitUpToMs: 0 } });
    if (state.state !== 'COMPLETED') return undefined;
    const vars = await values(instance, instance);
    return (vars.bResult as Record<string, unknown> | undefined)?.action === action ? vars : undefined;
  }, 'persisted B result ' + action);
}
for (const scenario of ['accepted-closure', 'mixed-unresolved', 'targeted-unchanged', 'targeted-changed']) {
  const processId = `BRFN_FeedbackProbe_${runId}_${scenario.replaceAll('-', '_')}`;
  const jobTypes = Object.fromEntries(Object.keys(B_JOBS).map(name => [name, `brfn-feedback-${runId}-${scenario}-${name}`])) as Record<keyof typeof B_JOBS, string>;
  let xml = readFileSync(resolve(PROJECT_ROOT, 'models/operational-b/BRFN_FunctionalityB.bpmn'), 'utf8').replaceAll('BRFN_FunctionalityB', processId);
  for (const name of Object.keys(B_JOBS) as (keyof typeof B_JOBS)[]) xml = xml.replaceAll(B_JOBS[name], jobTypes[name]);
  const databasePath = resolve(directory, scenario, 'brfn-demo.sqlite'); createDemoDatabase(databasePath, 'confirmed');
  const store = new CaseStore(databasePath); const adapter = new NotificationAdapter(databasePath);
  const workers = startAllWorkers(client, config, store, adapter, notificationPolicy, reviewPolicy,
    scenario === 'accepted-closure' ? {} : { 'CUS-02': 'failed' }, jobTypes);
  const instances: ProcessInstanceKey[] = []; const completed: string[] = []; const observations: unknown[] = [];
  const start = async () => {
    const saved = store.getIncident('INC-DEMO-01')!;
    const result = await client.createProcessInstance({ processDefinitionId: ProcessDefinitionId.assumeExists(processId), variables: {
      incidentId: saved.incidentId, incidentRevision: saved.incidentRevision, handoverMode: 'communicationAndReview', handover: saved.handover } });
    instances.push(result.processInstanceKey); return result.processInstanceKey;
  };
  const prepare = async (instance: ProcessInstanceKey) => {
    const t = await task(instance, 'PrepareCommunication', completed);
    const display = await values(instance, t.elementInstanceKey);
    observations.push({ stage: 'prepare', instance, display });
    await complete(t, { messageSummary: 'Follow the updated fictional product concern advice.', notificationChannel: 'email' }, completed);
    return display;
  };
  const follow = async (instance: ProcessInstanceKey) => {
    const t = await task(instance, 'FollowUpContact', completed); const display = await values(instance, t.elementInstanceKey);
    assert.equal(display.recipientRef, 'CUS-02');
    await complete(t, { followUpAction: 'escalate', followUpOutcome: 'noContact', followUpReason: 'Fictional contact remains unresolved.', followUpEvidenceRef: null }, completed);
    observations.push({ stage: 'unresolvedFollowUp', instance, display });
  };
  try {
    await client.createDeployment({ resources: [new File([xml], processId + '.bpmn', { type: 'application/xml' }),
      ...['prepare-communication.form', 'follow-up-contact.form', 'authorised-review.form'].map(name =>
        new File([readFileSync(resolve(PROJECT_ROOT, 'models/operational-b', name), 'utf8')], name, { type: 'application/json' }))] });
    let instance = await start(); const firstDisplay = await prepare(instance); assert.equal(firstDisplay.recipientCount, 2);
    if (scenario !== 'accepted-closure') await follow(instance);
    let review = await task(instance, 'AuthorisedReview', completed);
    observations.push({ stage: 'review', instance, display: await values(instance, review.elementInstanceKey) });
    if (scenario === 'accepted-closure') {
      assert.deepEqual(store.getIncident('INC-DEMO-01')!.handover.outstandingActions, ['authorisedReview']);
      await complete(review, { reviewDecision: 'closed', reviewReason: 'Sending completed under the explicit accepted-sending demo policy.', requestedWork: null }, completed);
      const returned = await outcome(instance, 'closed'); const decision = store.listRecords('INC-DEMO-01', 'reviewDecision')[0]!;
      assert.equal((returned.bResult as Record<string, unknown>).authorisedReviewId, decision.recordId);
      assert.equal(returned.incidentRevision, decision.revision); assert.equal(decision.data.requiredActionsComplete, true);
      assert.equal(store.listRecords('INC-DEMO-01', 'followUp').length, 0);
      observations.push({ stage: 'authorisedReturn', instance, bResult: returned.bResult, incidentRevision: returned.incidentRevision });
    } else if (scenario === 'mixed-unresolved') {
      await complete(review, { reviewDecision: 'closed', reviewReason: 'Attempt closure with unresolved fictional follow-up.', requestedWork: null }, completed);
      review = await task(instance, 'AuthorisedReview', completed); const display = await values(instance, review.elementInstanceKey);
      assert.match(String(display.reviewFeedback), /follow-up|Outstanding action/);
      assert.equal(store.listRecords('INC-DEMO-01', 'reviewDecision').length, 0);
      observations.push({ stage: 'closureCorrected', instance, display });
    } else {
      const original = store.listRecords('INC-DEMO-01', 'notificationAttempt');
      await complete(review, { reviewDecision: 'both', reviewReason: 'Reinvestigate before a targeted repeat notice.',
        requestedWork: 'Investigation: Recheck producer findings.\nCommunication: Send revised advice.\nRecipients: CUS-02' }, completed);
      const first = await outcome(instance, 'both'); const workRef = (first.bResult as Record<string, unknown>).furtherWorkRef as string;
      const before = store.getIncident('INC-DEMO-01')!; const findings = before.handover.findings + (scenario === 'targeted-changed' ? ' Updated producer findings.' : '');
      store.saveChange({ incidentId: before.incidentId, expectedRevision: before.incidentRevision, operationId: 'A-STUB-fulfils-investigation', owner: 'A', changeKind: 'fictionalARecordStub',
        handover: { ...before.handover, findings, outstandingActions: before.handover.outstandingActions.filter(a => a !== 'investigation') }, records: [
          { recordId: 'A-STUB-INVESTIGATION', kind: 'investigation', data: { riskFinding: before.handover.riskFinding, findings },
            links: [{ targetRecordId: workRef, relation: 'fulfilsWork' }] }] });
      instance = await start(); const t = await task(instance, 'PrepareCommunication', completed);
      const root = await values(instance, instance); const plan = root.bPlan as { targets: { customerId: string; orderLinks: { orderId: string }[] }[] };
      assert.deepEqual(plan.targets.map(r => r.customerId), ['CUS-02']); assert.deepEqual(plan.targets[0]!.orderLinks.map(o => o.orderId), ['ORD-03']);
      await complete(t, { messageSummary: 'Targeted updated fictional advice.', notificationChannel: 'email' }, completed);
      // Both the earlier failed notice and this failed repeat remain unresolved.
      // The queue presents each exact attempt once in this visit.
      await follow(instance); await follow(instance); review = await task(instance, 'AuthorisedReview', completed);
      const saved = store.listRecords('INC-DEMO-01', 'notificationAttempt'); assert.equal(saved.length, 3);
      for (const old of original) assert.deepEqual(saved.find(a => a.recordId === old.recordId), old);
      await complete(review, { reviewDecision: 'investigate', reviewReason: 'Keep unresolved work open.', requestedWork: 'Check remaining producer evidence.' }, completed);
      await outcome(instance, 'investigate');
      observations.push({ stage: 'targetedRevisit', instance, targets: plan.targets, workRef, attemptsPreserved: true, note: 'A record stub only.' });
    }
    const snapshot = store.readCase('INC-DEMO-01')!; assert.equal(snapshot.incident.state, 'open');
    for (const decision of snapshot.records.filter(r => r.kind === 'reviewDecision')) {
      const proof = decision.data.operatorCompletion as Record<string, unknown>; assert.equal(proof.actorId, config.username);
      assert.ok(completed.includes(String(proof.userTaskKey)));
    }
    reports.push({ scenario, processId, instances, completedTaskKeys: completed, observations, caseRevision: snapshot.incident.incidentRevision, result: 'passed' });
    console.log(JSON.stringify({ scenario, result: 'passed' }));
  } finally {
    await workers.stop();
    try { for (const instance of instances) {
      if ((await client.getProcessInstance({ processInstanceKey: instance }, { consistency: { waitUpToMs: 0 } })).state === 'ACTIVE') {
        await client.cancelProcessInstance({ processInstanceKey: instance });
      }
    } } finally { adapter.close(); store.close(); }
  }
}
const reportPath = resolve(directory, 'run.json');
writeFileSync(reportPath, JSON.stringify({ runId, scope: 'Native B workflow with original Forms, unique diagnostic process/job IDs, isolated databases, simulator and labelled A record stub. No real A run.',
  notificationPolicy, reviewPolicy, reports }, null, 2));
console.log(JSON.stringify({ result: 'passed', scenarios: reports.length, reportPath }));
