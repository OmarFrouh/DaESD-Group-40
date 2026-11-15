import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { setTimeout } from 'node:timers/promises';
import { ElementId, ProcessDefinitionId, type ProcessInstanceKey, type ScopeKey } from '@camunda8/orchestration-cluster-api';
import { createClient, PROJECT_ROOT, readConfig } from './config.js';
import { B_JOBS } from './contracts.js';
import { CaseStore, type NewRecord } from './storage.js';
import { createDemoDatabase } from './seed-database.js';
import { NotificationAdapter } from './notification-adapter.js';
import { parseDemoPolicy } from './notification-policy.js';
import { parseReviewPolicy } from './review-policy.js';
import { startAllWorkers } from './review-registry.js';

const config = readConfig(); const client = createClient(config);
const notificationPolicy = parseDemoPolicy(JSON.parse(readFileSync(resolve(PROJECT_ROOT, 'runtime/notification-demo.json'), 'utf8')));
const reviewPolicy = parseReviewPolicy(JSON.parse(readFileSync(resolve(PROJECT_ROOT, 'runtime/review-demo.json'), 'utf8')));
const runId = randomUUID().replaceAll('-', ''); const directory = resolve(PROJECT_ROOT, '.local/step6-probes', runId);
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
  const result = await client.searchVariables({ filter: { processInstanceKey: instance,
    scopeKey: scope }, page: { limit: 100 } }, { consistency: { waitUpToMs: 0 } });
  const fields: Record<string, unknown> = {};
  for (const v of result.items) {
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
  }, `completed B result ${action}`);
}
const cases = ['zero-closure', 'contact-closure', 'blocked-correction', 'communication-loop', 'both-revisit', 'denied-reviewer', 'stale-review'];
const selected = process.env.BRFN_PROBE_SCENARIOS?.split(',') ?? cases;
assert.ok(selected.length && selected.every(s => cases.includes(s)));
for (const scenario of selected) {
  const profile = ['zero-closure', 'denied-reviewer', 'stale-review'].includes(scenario) ? 'no-matches' : 'review-only';
  const processId = `BRFN_Step6Probe_${runId}_${scenario.replaceAll('-', '_')}`;
  const jobTypes = Object.fromEntries(Object.keys(B_JOBS).map(name => [name, `brfn-step6-${runId}-${scenario}-${name}`])) as Record<keyof typeof B_JOBS, string>;
  let xml = readFileSync(resolve(PROJECT_ROOT, 'models/operational-b/BRFN_FunctionalityB.bpmn'), 'utf8').replaceAll('BRFN_FunctionalityB', processId);
  for (const name of Object.keys(B_JOBS) as (keyof typeof B_JOBS)[]) xml = xml.replaceAll(B_JOBS[name], jobTypes[name]);
  const databasePath = resolve(directory, scenario, 'brfn-demo.sqlite'); createDemoDatabase(databasePath, profile);
  const store = new CaseStore(databasePath); const adapter = new NotificationAdapter(databasePath);
  const input = JSON.parse(readFileSync(resolve(PROJECT_ROOT, `examples/functionality-b/handover-inputs/${profile}.json`), 'utf8'));
  if (scenario === 'contact-closure') {
    const records: NewRecord[] = [];
    for (const a of store.listRecords(input.incidentId, 'notificationAttempt')) {
      const evidenceId = `FICTIONAL-CONTACT-${a.recordId}`; const followId = `FICTIONAL-FOLLOW-${a.recordId}`;
      records.push({ recordId: evidenceId, kind: 'followUp', data: { fictionalSeed: true, evidenceType: 'customerContact', customerId: a.data.customerId!,
        concernKey: a.data.concernKey!, orderIds: a.data.orderIds!, description: 'Explicit fictional prior-contact evidence for the review demonstration.' } });
      records.push({ recordId: followId, kind: 'followUp', data: { fictionalSeed: true, customerId: a.data.customerId!, followUpAction: 'manualContact',
        followUpOutcome: 'contactEvidenced', followUpEvidenceRef: evidenceId }, links: [
        { targetRecordId: a.recordId, relation: 'priorAttempt' }, { targetRecordId: evidenceId, relation: 'contactEvidence' }] });
    }
    store.saveChange({ incidentId: input.incidentId, expectedRevision: 3, operationId: 'explicit-prior-contact-fixture', owner: 'B', changeKind: 'fictionalContactPrerequisite', records });
  }
  const policy = scenario === 'denied-reviewer' ? parseReviewPolicy({ ...reviewPolicy, reviewerIds: ['other-fictional-reviewer'] }) : reviewPolicy;
  const workers = startAllWorkers(client, config, store, adapter, notificationPolicy, policy, {}, jobTypes);
  const instances: ProcessInstanceKey[] = []; const completed: string[] = []; const observations: unknown[] = [];
  const start = async () => {
    const saved = store.getIncident(input.incidentId)!;
    const result = await client.createProcessInstance({ processDefinitionId: ProcessDefinitionId.assumeExists(processId), variables: {
      incidentId: saved.incidentId, incidentRevision: saved.incidentRevision, handoverMode: input.handoverMode, handover: saved.handover } });
    instances.push(result.processInstanceKey); return result.processInstanceKey;
  };
  try {
    await client.createDeployment({ resources: [new File([xml], processId + '.bpmn', { type: 'application/xml' }),
      ...['prepare-communication.form', 'follow-up-contact.form', 'authorised-review.form'].map(name =>
        new File([readFileSync(resolve(PROJECT_ROOT, 'models/operational-b', name), 'utf8')], name, { type: 'application/json' }))] });
    let instance = await start(); let review = await task(instance, 'AuthorisedReview', completed);
    let display = await values(instance, review.elementInstanceKey);
    assert.equal(display.saleStatus, 'suspended'); assert.ok(typeof display.contactOutcomes === 'string');
    observations.push({ stage: 'reviewForm', instance, taskKey: review.userTaskKey, fields: display });
    if (scenario === 'denied-reviewer' || scenario === 'stale-review') {
      if (scenario === 'stale-review') store.saveChange({ incidentId: input.incidentId, expectedRevision: 4, operationId: 'external-A-case-change', owner: 'A', changeKind: 'fictionalConcurrentCaseChange', records: [] });
      await complete(review, { reviewDecision: 'closed', reviewReason: 'Fictional closure attempt.', requestedWork: null }, completed);
      const recovery = await task(instance, 'RecoverOpenCase', completed);
      observations.push({ stage: 'recovered', taskKey: recovery.userTaskKey, variables: await values(instance, instance) });
      assert.equal(store.listRecords(input.incidentId, 'reviewDecision').length, 0);
    } else if (scenario === 'zero-closure' || scenario === 'contact-closure') {
      await complete(review, { reviewDecision: 'closed', reviewReason: 'Required work verified under the explicit local rehearsal policy.', requestedWork: null }, completed);
      const result = await outcome(instance, 'closed'); assert.equal(result.incidentRevision, 5);
      const bResult = result.bResult as Record<string, unknown>;
      const saved = store.listRecords(input.incidentId, 'reviewDecision').find(r => r.recordId === bResult.authorisedReviewId);
      assert.equal(saved?.revision, 5); assert.equal(saved?.data.reviewerId, config.username);
      assert.equal(saved?.data.requiredActionsComplete, true); assert.equal(store.getIncident(input.incidentId)?.state, 'open');
      observations.push({ stage: 'published', instance, bResult, incidentRevision: result.incidentRevision });
    } else if (scenario === 'blocked-correction') {
      await complete(review, { reviewDecision: 'closed', reviewReason: 'Attempt closure without contact proof.', requestedWork: null }, completed);
      review = await task(instance, 'AuthorisedReview', completed); display = await values(instance, review.elementInstanceKey);
      assert.match(String(display.reviewFeedback), /contact evidence/i); assert.equal(store.getIncident(input.incidentId)?.incidentRevision, 3);
      await complete(review, { reviewDecision: 'investigate', reviewReason: 'Further evidence required.', requestedWork: 'Recheck producer evidence before resolution.' }, completed);
      observations.push({ stage: 'correctedAndPublished', instance, variables: await outcome(instance, 'investigate') });
    } else if (scenario === 'communication-loop') {
      await complete(review, { reviewDecision: 'communication', reviewReason: 'A clarified notice is required for one affected customer.',
        requestedWork: 'Send clarified instructions.\nRecipients: CUS-02' }, completed);
      const prepare = await task(instance, 'PrepareCommunication', completed); const fields = await values(instance, prepare.elementInstanceKey);
      assert.equal(fields.recipientCount, 1); assert.equal(fields.targetOrderRefs, 'ORD-03');
      await complete(prepare, { messageSummary: 'Please follow this clarified fictional product advice.', notificationChannel: 'email' }, completed);
      review = await task(instance, 'AuthorisedReview', completed);
      await complete(review, { reviewDecision: 'investigate', reviewReason: 'Contact remains unproven; request further evidence.', requestedWork: 'Recheck producer evidence.' }, completed);
      const result = await outcome(instance, 'investigate'); assert.equal(result.incidentRevision, 8);
      assert.equal(store.listRecords(input.incidentId, 'notificationAttempt').filter(a => a.data.customerId === 'CUS-01').length, 1);
      assert.equal(store.listRecords(input.incidentId, 'notificationAttempt').filter(a => a.data.customerId === 'CUS-02').length, 2);
      observations.push({ stage: 'communicationStayedInB', instance, bResult: result.bResult, incidentRevision: result.incidentRevision });
    } else {
      await complete(review, { reviewDecision: 'both', reviewReason: 'Investigation must precede clarified communication.',
        requestedWork: 'Investigation: Recheck the producer batch.\nCommunication: Send clarified advice.\nRecipients: CUS-02' }, completed);
      const first = await outcome(instance, 'both'); assert.equal(first.incidentRevision, 4);
      const workRef = (first.bResult as Record<string, unknown>).furtherWorkRef as string;
      observations.push({ stage: 'firstReturn', instance, bResult: first.bResult, incidentRevision: first.incidentRevision });
      const premature = await start(); await task(premature, 'RecoverOpenCase', completed);
      assert.equal(store.listRecords(input.incidentId, 'notificationAttempt').length, 2);
      await client.cancelProcessInstance({ processInstanceKey: premature });
      const before = store.getIncident(input.incidentId)!;
      store.saveChange({ incidentId: input.incidentId, expectedRevision: 4, operationId: 'A-STUB-fulfils-investigation', owner: 'A', changeKind: 'fictionalARecordStub',
        handover: { ...before.handover, outstandingActions: before.handover.outstandingActions.filter(a => a !== 'investigation') }, records: [
          { recordId: 'A-STUB-INVESTIGATION', kind: 'investigation', data: { fictionalSeed: true, riskFinding: before.handover.riskFinding, findings: before.handover.findings },
            links: [{ targetRecordId: workRef, relation: 'fulfilsWork' }] }] });
      instance = await start(); const prepare = await task(instance, 'PrepareCommunication', completed);
      const fields = await values(instance, prepare.elementInstanceKey); assert.equal(fields.recipientCount, 1);
      await complete(prepare, { messageSummary: 'Please follow the clarified fictional product instructions.', notificationChannel: 'email' }, completed);
      review = await task(instance, 'AuthorisedReview', completed);
      await complete(review, { reviewDecision: 'investigate', reviewReason: 'Continue gathering evidence.', requestedWork: 'Gather the remaining producer evidence.' }, completed);
      const last = await outcome(instance, 'investigate'); assert.equal(last.incidentRevision, 9);
      assert.equal(store.listRecords(input.incidentId, 'notificationAttempt').length, 3);
      observations.push({ stage: 'revisitAfterExplicitARecordStub', instance, bResult: last.bResult, incidentRevision: last.incidentRevision,
        note: 'A record stub only; actual Functionality A workflow/call binding was not tested.' });
    }
    const snapshot = store.readCase(input.incidentId)!;
    assert.equal(snapshot.incident.state, 'open');
    for (const r of snapshot.records.filter(r => r.kind === 'reviewDecision')) {
      const proof = r.data.operatorCompletion as unknown as Record<string, unknown>;
      assert.equal(proof.actorId, config.username); assert.ok(completed.includes(String(proof.userTaskKey)));
    }
    reports.push({ scenario, processId, instances, databasePath, completedTaskKeys: completed, observations,
      caseRevision: snapshot.incident.incidentRevision, caseState: snapshot.incident.state, result: 'passed' });
    console.log(JSON.stringify({ scenario, instances, caseRevision: snapshot.incident.incidentRevision, result: 'passed' }));
  } finally {
    await workers.stop();
    try { for (const instance of instances) {
      const current = await client.getProcessInstance({ processInstanceKey: instance }, { consistency: { waitUpToMs: 0 } });
      if (current.state === 'ACTIVE') await client.cancelProcessInstance({ processInstanceKey: instance });
    } } finally { adapter.close(); store.close(); }
  }
}
const reportPath = resolve(directory, 'run.json');
writeFileSync(reportPath, JSON.stringify({ scope: 'All seven B workers, local policies; explicit fictional contact prerequisites and A record stub where labelled. No actual A workflow or real notifications.',
  runId, reviewPolicy, reports }, null, 2));
console.log(JSON.stringify({ result: 'passed', scenarios: reports.length, reportPath }));
