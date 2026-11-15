import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';
import { Worker } from 'node:worker_threads';
import { spawnSync } from 'node:child_process';
import { test } from 'node:test';
import { PROJECT_ROOT } from '../config.js';
import { createDemoDatabase } from '../seed-database.js';
import { CaseStore, openDatabase } from '../storage.js';
import { migrateDatabase } from '../database-migrations.js';
import { NotificationAdapter, NotificationError, normalizeRequest, type NotificationRequest } from '../notification-adapter.js';
import { NotificationWorkers, type SavedSend, type SavedFollowUp } from '../notification-workers.js';
import { parseDemoPolicy, readDemoPolicy } from '../notification-policy.js';
import { CommunicationWorkers } from '../communication-workers.js';
import type { HandoverInput, JsonObject } from '../case-data.js';
import type { OperatorCompletion } from '../operator-completion.js';

const policy = parseDemoPolicy(JSON.parse(readFileSync(resolve(PROJECT_ROOT, 'runtime/notification-demo.json'), 'utf8')));
function setup(t: { after(fn: () => void): void }) {
  const directory = mkdtempSync(resolve(tmpdir(), 'brfn-notification-')); const path = resolve(directory, 'brfn-demo.sqlite');
  createDemoDatabase(path, 'confirmed'); const store = new CaseStore(path); const adapter = new NotificationAdapter(path);
  t.after(() => { adapter.close(); store.close(); rmSync(directory, { recursive: true }); });
  const caller = JSON.parse(readFileSync(resolve(PROJECT_ROOT, 'examples/functionality-b/handover-inputs/confirmed.json'), 'utf8')) as HandoverInput;
  const communication = new CommunicationWorkers(store);
  const bPlan = communication.assess({ ...caller, ...communication.load(caller) }).bPlan;
  assert.equal(bPlan.route, 'prepare');
  const draft: JsonObject = { messageSummary: 'Please keep this fictional product aside and follow the operator instructions.', notificationChannel: 'email' };
  const value = { ...caller, bPlan, bMessageDraft: draft };
  const completion = operator(caller, 'PrepareCommunication', draft);
  return { directory, path, store, adapter, caller, value, completion };
}
function operator(caller: HandoverInput, elementId: OperatorCompletion['elementId'], submission: JsonObject, key = '1003'): OperatorCompletion {
  return { actorId: 'demo', auditLogKey: `1-${key}`, timestamp: new Date().toISOString(), processInstanceKey: '1001',
    elementInstanceKey: '1002', userTaskKey: key, elementId, incidentId: caller.incidentId,
    incidentRevision: caller.incidentRevision, submission };
}
function request(overrides: Partial<NotificationRequest> = {}): NotificationRequest {
  return { operationId: 'OP-ONE', incidentId: 'INC-DEMO-01', customerId: 'CUS-01', orderIds: ['ORD-02', 'ORD-01'],
    intendedAttempt: 1, channel: 'email', destination: 'customer01@brfn.example',
    message: { version: 'v1', purpose: 'incidentConcern', subject: 'Fictional notice', body: 'Local simulation only.' }, ...overrides };
}
function counts(path: string) {
  const db = openDatabase(path, true);
  try { return { operations: Number(db.prepare('SELECT count(*) AS n FROM notification_operations').get()?.n),
    terminal: Number(db.prepare("SELECT count(*) AS n FROM notification_operations WHERE state = 'terminal'").get()?.n),
    invocations: Number(db.prepare('SELECT count(*) AS n FROM notification_invocations').get()?.n) }; } finally { db.close(); }
}
function saved(result: ReturnType<NotificationWorkers['send']>['bSend']): SavedSend {
  assert.notEqual(result.route, 'recover', JSON.stringify(result)); return result as SavedSend;
}

test('journal replays original timestamps and references after reopening; reordered orders are the same request', t => {
  const { path, adapter, store } = setup(t);
  const first = adapter.invoke(request()); const reopened = new NotificationAdapter(path);
  try { assert.deepEqual(reopened.invoke({ ...request(), orderIds: ['ORD-01', 'ORD-02'] }, 'failed'), first); }
  finally { reopened.close(); }
  assert.deepEqual(counts(path), { operations: 1, terminal: 1, invocations: 2 });
  assert.equal(store.getIncident('INC-DEMO-01')?.incidentRevision, 3, 'technical replay does not change case revision');
});

test('journal rejects changed immutable content, duplicate orders and non-fictional destinations', t => {
  const { adapter, path } = setup(t); adapter.invoke(request());
  for (const changed of [request({ destination: 'other@brfn.example' }), request({ message: { ...request().message, body: 'Different message' } })]) {
    assert.throws(() => adapter.invoke(changed), (e: unknown) => e instanceof NotificationError && e.code === 'operationConflict');
  }
  assert.throws(() => adapter.invoke(request({ orderIds: ['ORD-01', 'ORD-01'] })));
  assert.throws(() => adapter.invoke(request({ destination: 'real@example.com' })));
  assert.deepEqual(counts(path), { operations: 1, terminal: 1, invocations: 1 });
});

test('failed contact is terminal; temporary unavailability can recover under the same identity', t => {
  const { adapter } = setup(t);
  const failure = adapter.invoke(request(), 'failed'); assert.equal(failure.outcome, 'failed'); assert.ok(failure.reason);
  assert.deepEqual(adapter.invoke(request(), 'accepted'), failure);
  const second = request({ operationId: 'OP-TWO' });
  assert.throws(() => adapter.invoke(second, 'serviceUnavailable'));
  assert.equal(adapter.invoke(second).outcome, 'accepted');
});

test('interruption before commit rolls back; interruption after commit reconciles without another terminal event', t => {
  const { adapter, path } = setup(t);
  assert.throws(() => adapter.invoke(request(), 'interruptBeforeCommit'));
  assert.deepEqual(counts(path), { operations: 0, terminal: 0, invocations: 0 });
  assert.throws(() => adapter.invoke(request(), 'interruptAfterCommit'));
  assert.equal(counts(path).terminal, 1);
  assert.equal(adapter.invoke(request()).outcome, 'accepted'); assert.equal(counts(path).terminal, 1);
});

test('a fresh process retrieves the committed result after a sending process exits before saving business evidence', t => {
  const { adapter, path, store } = setup(t);
  const modulePath = new URL('../notification-adapter.js', import.meta.url).href;
  const code = `const {NotificationAdapter}=await import(${JSON.stringify(modulePath)});
    const adapter=new NotificationAdapter(${JSON.stringify(path)});
    try{adapter.invoke(${JSON.stringify(request())},'interruptAfterCommit');}catch(error){
      if(error.code==='acceptanceUnknown')process.exit(23);throw error;}`;
  const exited = spawnSync(process.execPath, ['--input-type=module', '-e', code], { encoding: 'utf8', timeout: 10_000, windowsHide: true });
  assert.equal(exited.status, 23, exited.stderr);
  assert.equal(store.listRecords('INC-DEMO-01', 'notificationAttempt').length, 0);
  const replay = adapter.invoke(request()); assert.equal(replay.outcome, 'accepted');
  assert.deepEqual(counts(path), { operations: 1, terminal: 1, invocations: 2 });
});

test('unknown acceptance remains unknown until an explicit simulator reconciliation records its explanation', t => {
  const { adapter, path } = setup(t);
  assert.throws(() => adapter.invoke(request(), 'acceptanceUnknown'));
  assert.throws(() => adapter.invoke(request(), 'accepted'));
  assert.deepEqual(adapter.unresolved('INC-DEMO-01'), ['OP-ONE']); assert.equal(counts(path).terminal, 0);
  const result = adapter.reconcile('OP-ONE', 'accepted', { explanation: 'Explicit fictional simulator reconciliation for this test.' });
  assert.deepEqual(adapter.invoke(request()), result); assert.deepEqual(adapter.unresolved('INC-DEMO-01'), []);
  const db = openDatabase(path, true);
  try { assert.match(String(db.prepare("SELECT details_json FROM notification_invocations WHERE outcome = 'reconciled'").get()?.details_json), /fictional simulator reconciliation/); }
  finally { db.close(); }
});

test('two parallel workers invoke one identity with one durable terminal event', async t => {
  const { path } = setup(t);
  const start = new SharedArrayBuffer(4); const modulePath = new URL('../notification-adapter.js', import.meta.url).href;
  let ready = 0;
  const promises = [0, 1].map(() => new Promise<unknown>((resolve, reject) => {
    let result: unknown;
    const worker = new Worker(`const {parentPort,workerData}=require('node:worker_threads');
      (async()=>{const {NotificationAdapter}=await import(workerData.modulePath); const a=new NotificationAdapter(workerData.path);
      parentPort.postMessage({ready:true}); Atomics.wait(new Int32Array(workerData.start),0,0,10000);
      try{parentPort.postMessage({result:a.invoke(workerData.request)});}finally{a.close();}})().catch(e=>{throw e;});`,
      { eval: true, workerData: { path, modulePath, start, request: request() } });
    worker.on('message', message => {
      if (message.ready) { ready++; if (ready === 2) { Atomics.store(new Int32Array(start), 0, 1); Atomics.notify(new Int32Array(start), 0); } }
      else result = message.result;
    });
    worker.once('error', reject);
    worker.once('exit', code => { if (code !== 0 || result === undefined) reject(new Error(`worker exit ${code}`)); else resolve(result); });
  }));
  const results = await Promise.all(promises); assert.deepEqual(results[0], results[1]);
  assert.deepEqual(counts(path), { operations: 1, terminal: 1, invocations: 2 });
});

test('additive version-1 migration is idempotent and preserves case rows and revision', t => {
  const { path, store } = setup(t); const before = store.readCase('INC-DEMO-01');
  const db = openDatabase(path);
  try {
    db.exec('DROP TABLE notification_invocations; DROP TABLE notification_operations; PRAGMA user_version = 1');
    migrateDatabase(db); migrateDatabase(db);
    assert.equal(db.prepare('PRAGMA user_version').get()?.user_version, 2);
    assert.deepEqual(db.prepare('PRAGMA foreign_key_check').all(), []);
  } finally { db.close(); }
  assert.deepEqual(store.readCase('INC-DEMO-01'), before);
});

test('mixed send commits one attempt per recipient, preserves orders and replays after worker restart', t => {
  const { path, store, adapter, value, completion } = setup(t);
  const workers = new NotificationWorkers(store, adapter, policy, { 'CUS-02': 'failed' });
  const result = saved(workers.send(value, completion).bSend);
  assert.equal(result.route, 'followUp'); assert.equal(result.followUpContext?.recipientRef, 'CUS-02');
  assert.equal(result.savedRevision, 7); assert.equal(store.getIncident('INC-DEMO-01')?.incidentRevision, 7);
  const attempts = store.listRecords('INC-DEMO-01', 'notificationAttempt'); assert.equal(attempts.length, 2);
  assert.deepEqual(attempts.find(r => r.data.customerId === 'CUS-01')?.data.orderIds, ['ORD-01', 'ORD-02']);
  assert.equal(attempts.find(r => r.data.customerId === 'CUS-01')?.data.status, 'accepted');
  assert.equal(attempts.find(r => r.data.customerId === 'CUS-02')?.data.status, 'failed');
  const reopened = new CaseStore(path); const journal = new NotificationAdapter(path);
  try { assert.deepEqual(new NotificationWorkers(reopened, journal, policy).send(value, completion).bSend, result); }
  finally { journal.close(); reopened.close(); }
  assert.equal(counts(path).terminal, 2); assert.equal(store.getIncident('INC-DEMO-01')?.incidentRevision, 7);
});

test('all accepted outcomes route to review with contact work still outstanding', t => {
  const { store, adapter, value, completion } = setup(t);
  const result = saved(new NotificationWorkers(store, adapter, policy).send(value, completion).bSend);
  assert.equal(result.route, 'review');
  assert.ok(store.getIncident('INC-DEMO-01')?.handover.outstandingActions.includes('contactCompletionPolicy'));
  assert.equal(store.getIncident('INC-DEMO-01')?.state, 'open');
});

test('partial technical failure preserves first recipient; retry recovers only remaining operations', t => {
  const { store, adapter, path, value, completion } = setup(t);
  const first = new NotificationWorkers(store, adapter, policy, { 'CUS-02': 'serviceUnavailable' }).send(value, completion).bSend;
  assert.equal(first.route, 'recover'); assert.equal(first.savedRevision, 5);
  assert.equal(store.listRecords('INC-DEMO-01', 'notificationAttempt').length, 1);
  const done = saved(new NotificationWorkers(store, adapter, policy).send(value, completion).bSend);
  assert.equal(done.savedRevision, 7); assert.equal(counts(path).terminal, 2);
  assert.equal(store.listRecords('INC-DEMO-01', 'notificationAttempt').length, 2);
});

test('after-commit interruption has durable acceptance and worker retry saves it once', t => {
  const { store, adapter, path, value, completion } = setup(t);
  assert.equal(new NotificationWorkers(store, adapter, policy, { 'CUS-01': 'interruptAfterCommit' }).send(value, completion).bSend.route, 'recover');
  assert.equal(counts(path).terminal, 1); assert.equal(store.listRecords('INC-DEMO-01', 'notificationAttempt').length, 0);
  assert.notEqual(new NotificationWorkers(store, adapter, policy).send(value, completion).bSend.route, 'recover');
  assert.equal(counts(path).terminal, 2); assert.equal(store.listRecords('INC-DEMO-01', 'notificationAttempt').length, 2);
});

test('operator denial, malformed draft and forged targets cannot reserve or send', t => {
  const { store, adapter, path, value, completion } = setup(t);
  const workers = new NotificationWorkers(store, adapter, policy);
  for (const evidence of [{ ...completion, actorId: 'not-permitted' }, { ...completion, incidentRevision: 2 }]) {
    assert.equal(workers.send(value, evidence).bSend.route, 'recover');
  }
  const bad = { messageSummary: '   ', notificationChannel: 'email' };
  assert.equal(workers.send({ ...value, bMessageDraft: bad }, { ...completion, submission: bad }).bSend.route, 'recover');
  assert.equal(workers.send({ ...value, bPlan: { ...value.bPlan, targets: [] } }, completion).bSend.route, 'recover');
  assert.deepEqual(counts(path), { operations: 0, terminal: 0, invocations: 0 });
  assert.equal(store.getIncident('INC-DEMO-01')?.incidentRevision, 3);
});

test('changed frozen draft and intervening unrelated writes recover without repeat sends', t => {
  const { store, adapter, path, value, completion } = setup(t);
  const workers = new NotificationWorkers(store, adapter, policy, { 'CUS-02': 'serviceUnavailable' });
  workers.send(value, completion);
  const changed: JsonObject = { ...value.bMessageDraft, messageSummary: 'Edited after freeze.' };
  assert.equal(workers.send({ ...value, bMessageDraft: changed }, { ...completion, submission: changed }).bSend.route, 'recover');
  store.saveChange({ incidentId: 'INC-DEMO-01', expectedRevision: 5, operationId: 'outside-change', owner: 'B', changeKind: 'test', records: [] });
  assert.equal(new NotificationWorkers(store, adapter, policy).send(value, completion).bSend.route, 'recover');
  assert.equal(counts(path).terminal, 1); assert.equal(store.getIncident('INC-DEMO-01')?.incidentRevision, 6);
});

test('a newly acknowledged current preparation can resume a frozen batch after unrelated case work', t => {
  const f = setup(t);
  new NotificationWorkers(f.store, f.adapter, policy, { 'CUS-02': 'serviceUnavailable' }).send(f.value, f.completion);
  f.store.saveChange({ incidentId: f.caller.incidentId, expectedRevision: 5, operationId: 'outside', owner: 'B', changeKind: 'test', records: [] });
  const caller = f.store.getIncident(f.caller.incidentId)!;
  const communication = new CommunicationWorkers(f.store);
  const bPlan = communication.assess({ ...caller, ...communication.load(caller) }).bPlan;
  assert.equal(bPlan.route, 'prepare');
  const proof = operator(caller, 'PrepareCommunication', f.value.bMessageDraft, '3003');
  const result = saved(new NotificationWorkers(f.store, f.adapter, policy).send({ ...caller, bPlan, bMessageDraft: f.value.bMessageDraft }, proof).bSend);
  assert.equal(result.savedRevision, 8); assert.equal(counts(f.path).terminal, 2);
  assert.equal(f.store.listRecords(f.caller.incidentId, 'notificationAttempt').length, 2);
});

test('an old completed send cannot return a fabricated latest revision after later work', t => {
  const f = setup(t); const workers = new NotificationWorkers(f.store, f.adapter, policy);
  workers.send(f.value, f.completion);
  f.store.saveChange({ incidentId: f.caller.incidentId, expectedRevision: 7, operationId: 'later-case-work', owner: 'A', changeKind: 'test', records: [] });
  const result = workers.send(f.value, f.completion).bSend;
  assert.equal(result.route, 'recover');
  assert.equal(f.store.getIncident(f.caller.incidentId)?.incidentRevision, 8); assert.equal(counts(f.path).terminal, 2);
});

function followValue(f: ReturnType<typeof setup>, sent: SavedSend, submission: JsonObject, key = '2003') {
  const stored = f.store.getIncident('INC-DEMO-01')!;
  const caller = { incidentId: stored.incidentId, incidentRevision: stored.incidentRevision, handoverMode: stored.handoverMode, handover: stored.handover };
  const completion = { ...operator(caller, 'FollowUpContact', submission, key), recipientRef: sent.followUpContext!.recipientRef,
    priorAttemptRef: sent.followUpContext!.priorAttemptRef };
  return { value: { ...caller, bFollowUpContext: sent.followUpContext, bFollowUpSubmission: submission }, completion };
}

test('manual unresolved follow-up saves once, retains accepted results and goes to review with work outstanding', t => {
  const f = setup(t); const workers = new NotificationWorkers(f.store, f.adapter, policy, { 'CUS-02': 'failed' });
  const sent = saved(workers.send(f.value, f.completion).bSend);
  const submission = { followUpAction: 'manualContact', followUpOutcome: 'noContact', followUpReason: 'Fictional phone was unanswered.', followUpEvidenceRef: null };
  const next = followValue(f, sent, submission);
  const result = workers.followUp(next.value, next.completion).bFollowUp;
  assert.equal(result.route, 'review'); assert.equal(result.savedRevision, 8);
  assert.deepEqual(workers.followUp(next.value, next.completion).bFollowUp, result);
  assert.equal(f.store.listRecords('INC-DEMO-01', 'followUp').length, 1);
  assert.equal(f.store.listRecords('INC-DEMO-01', 'notificationAttempt').length, 2);
  assert.ok(f.store.getIncident('INC-DEMO-01')?.handover.outstandingActions.includes('followUp'));
});

test('two failed customers advance the queue once each, with distinct task occurrences', t => {
  const f = setup(t); const workers = new NotificationWorkers(f.store, f.adapter, policy, { 'CUS-01': 'failed', 'CUS-02': 'failed' });
  const sent = saved(workers.send(f.value, f.completion).bSend);
  const submission = { followUpAction: 'escalate', followUpOutcome: 'pending', followUpReason: 'Fictional escalation remains pending.', followUpEvidenceRef: null };
  const first = followValue(f, sent, submission);
  const result = workers.followUp(first.value, first.completion).bFollowUp as SavedFollowUp;
  assert.equal(result.route, 'more'); assert.equal(result.followUpContext?.recipientRef, 'CUS-02');
  const second = followValue(f, { ...result, route: 'followUp' }, submission, '2004');
  assert.equal(workers.followUp(second.value, second.completion).bFollowUp.route, 'review');
  assert.equal(f.store.listRecords('INC-DEMO-01', 'followUp').length, 2);
});

test('contact evidence must be saved for the same customer, concern and covered orders; escalation cannot prove contact', t => {
  const f = setup(t); const workers = new NotificationWorkers(f.store, f.adapter, policy, { 'CUS-02': 'failed' });
  const sent = saved(workers.send(f.value, f.completion).bSend);
  const missing = { followUpAction: 'manualContact', followUpOutcome: 'contactEvidenced', followUpReason: 'Contact claimed.', followUpEvidenceRef: 'MISSING' };
  const denied = followValue(f, sent, missing); assert.equal(workers.followUp(denied.value, denied.completion).bFollowUp.route, 'recover');
  const escalation = followValue(f, sent, { ...missing, followUpAction: 'escalate' });
  assert.equal(workers.followUp(escalation.value, escalation.completion).bFollowUp.route, 'recover');
  const attempt = f.store.listRecords('INC-DEMO-01', 'notificationAttempt').find(r => r.data.customerId === 'CUS-02')!;
  f.store.saveChange({ incidentId: 'INC-DEMO-01', expectedRevision: 7, operationId: 'seed-contact-evidence', owner: 'B', changeKind: 'fictionalContactEvidence', records: [
    { recordId: 'CONTACT-EVIDENCE', kind: 'followUp', data: { fictionalSeed: true, evidenceType: 'customerContact', customerId: 'CUS-02',
      concernKey: attempt.data.concernKey!, orderIds: ['ORD-03'], description: 'Explicit fictional contact evidence for component testing.' } },
  ] });
  const valid = { ...missing, followUpEvidenceRef: 'CONTACT-EVIDENCE' }; const next = followValue(f, sent, valid, '2005');
  assert.equal(workers.followUp(next.value, next.completion).bFollowUp.route, 'review');
  assert.ok(f.store.getIncident('INC-DEMO-01')?.handover.outstandingActions.includes('customerCommunication'), 'other customer acceptance alone still is not contact evidence');
});

test('local simulation policy must be explicit and cannot claim agreed group authority', () => {
  assert.throws(() => readDemoPolicy({}));
  assert.throws(() => parseDemoPolicy({ ...policy, groupBusinessPolicyAgreed: true }));
  assert.throws(() => parseDemoPolicy({ ...policy, operatorIds: ['*'] }));
  assert.throws(() => parseDemoPolicy({ ...policy, operatorIds: new Array(1) }));
  assert.deepEqual(normalizeRequest(request()).orderIds, ['ORD-01', 'ORD-02']);
});
