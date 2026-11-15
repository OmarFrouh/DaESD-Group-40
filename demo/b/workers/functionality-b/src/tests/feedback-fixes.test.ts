import assert from 'node:assert/strict';
import { test } from 'node:test';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { resolve } from 'node:path';
import { tmpdir } from 'node:os';
import { PROJECT_ROOT } from '../config.js';
import { createDemoDatabase } from '../seed-database.js';
import { CaseStore, openDatabase, type NewRecord } from '../storage.js';
import { CommunicationWorkers } from '../communication-workers.js';
import { NotificationWorkers, type SavedSend } from '../notification-workers.js';
import { NotificationAdapter } from '../notification-adapter.js';
import { ReviewWorkers, type ReadyEvidence } from '../review-workers.js';
import { parseDemoPolicy } from '../notification-policy.js';
import { parseReviewPolicy, assertMatchingPolicies } from '../review-policy.js';
import type { OperatorCompletion } from '../operator-completion.js';
import type { JsonObject } from '../case-data.js';

const read = (name: string) => JSON.parse(readFileSync(resolve(PROJECT_ROOT, 'runtime', name), 'utf8'));
const notification = parseDemoPolicy(read('notification-accepted-demo.json'));
const reviewPolicy = parseReviewPolicy(read('review-accepted-demo.json'));
function fixture(t: { after(fn: () => void): void }, mixed = false) {
  const directory = mkdtempSync(resolve(tmpdir(), 'brfn-feedback-')); const path = resolve(directory, 'brfn-demo.sqlite');
  createDemoDatabase(path, 'confirmed'); const store = new CaseStore(path); const adapter = new NotificationAdapter(path);
  t.after(() => { adapter.close(); store.close(); rmSync(directory, { recursive: true }); });
  const communication = new CommunicationWorkers(store, notification.contactCompletion);
  const notifications = new NotificationWorkers(store, adapter, notification, mixed ? { 'CUS-02': 'failed' } : {});
  const review = new ReviewWorkers(store, reviewPolicy); let key = 2000;
  const caller = () => store.getIncident('INC-DEMO-01')!;
  const proof = (elementId: OperatorCompletion['elementId'], submission: JsonObject): OperatorCompletion => ({
    actorId: 'demo', auditLogKey: `1-${++key}`, timestamp: new Date().toISOString(), processInstanceKey: '1001', elementInstanceKey: '1002',
    userTaskKey: String(key), elementId, incidentId: caller().incidentId, incidentRevision: caller().incidentRevision, submission });
  const send = () => {
    const input = caller(); const bPlan = communication.assess({ ...input, ...communication.load(input) }).bPlan;
    assert.equal(bPlan.route, 'prepare', JSON.stringify(bPlan));
    const draft = { messageSummary: 'Confirmed fictional product concern: follow this updated fictional advice.', notificationChannel: 'email' };
    const result = notifications.send({ ...input, bPlan, bMessageDraft: draft }, proof('PrepareCommunication', draft)).bSend;
    assert.notEqual(result.route, 'recover', JSON.stringify(result)); return result as SavedSend;
  };
  const submit = (decision: string, requestedWork: string | null = null) => {
    const bEvidence = review.assemble(caller()).bEvidence; assert.equal(bEvidence.status, 'ready', JSON.stringify(bEvidence));
    const submission: JsonObject = { reviewDecision: decision, reviewReason: 'Fictional review under the selected demo rule.', requestedWork };
    const completion = proof('AuthorisedReview', submission); completion.reviewContext = (bEvidence as ReadyEvidence).reviewContext;
    const value = { ...caller(), bEvidence, bReviewSubmission: submission };
    return { value, completion, result: review.review(value, completion).bReview };
  };
  const follow = (sent: SavedSend) => {
    assert.ok(sent.followUpContext);
    const submission: JsonObject = { followUpAction: 'escalate', followUpOutcome: 'noContact', followUpReason: 'Unresolved fictional follow-up.', followUpEvidenceRef: null };
    const completion = { ...proof('FollowUpContact', submission), recipientRef: sent.followUpContext.recipientRef, priorAttemptRef: sent.followUpContext.priorAttemptRef };
    const result = notifications.followUp({ ...caller(), bFollowUpContext: sent.followUpContext, bFollowUpSubmission: submission }, completion).bFollowUp;
    assert.equal(result.route, 'review', JSON.stringify(result));
  };
  return { path, store, adapter, communication, notifications, review, caller, proof, send, submit, follow };
}
function returnFromA(f: ReturnType<typeof fixture>, changed: boolean, additional = false) {
  const decision = f.submit('both', 'Investigation: Recheck the producer evidence.\nCommunication: Send revised advice.\nRecipients: CUS-02').result;
  assert.equal(decision.route, 'return', JSON.stringify(decision));
  if (decision.route !== 'return' || decision.result.action !== 'both') throw new Error('Expected both');
  const workRef = decision.result.furtherWorkRef; const before = f.caller();
  const findings = before.handover.findings + (changed ? ' Updated producer findings.' : '');
  const links = [...before.handover.orderLinks, ...(additional ? [{ orderId: 'ORD-04', fulfilmentStatus: 'fulfilled' }] : [])];
  const records: NewRecord[] = [{ recordId: 'A-REINVESTIGATION', kind: 'investigation', data: { riskFinding: 'confirmed', findings },
    links: [{ targetRecordId: workRef, relation: 'fulfilsWork' }] }];
  if (additional) {
    const db = openDatabase(f.path); try { db.prepare("UPDATE order_items SET product_id='PROD-01' WHERE order_id='ORD-04'").run(); } finally { db.close(); }
    records.push({ recordId: 'A-UPDATED-LOOKUP', kind: 'lookup', data: { productId: 'PROD-01', status: 'matched', orderLinks: links } });
  }
  f.store.saveChange({ incidentId: before.incidentId, expectedRevision: before.incidentRevision, operationId: 'A-FULFILS-WORK', owner: 'A', changeKind: 'testARecordStub',
    handover: { ...before.handover, findings, orderLinks: links, outstandingActions: before.handover.outstandingActions.filter(a => a !== 'investigation') }, records });
  return workRef;
}

for (const changed of [false, true]) test(`explicit repeat scope survives ${changed ? 'changed' : 'unchanged'} findings and the completed send`, t => {
  const f = fixture(t, true); const initial = f.send(); f.follow(initial);
  const attempts = f.store.listRecords(f.caller().incidentId, 'notificationAttempt');
  const workRef = returnFromA(f, changed);
  const plan = f.communication.assess({ ...f.caller(), ...f.communication.load(f.caller()) }).bPlan;
  assert.equal(plan.route, 'prepare'); if (plan.route !== 'prepare') return;
  assert.deepEqual(plan.targets.map(r => r.customerId), ['CUS-02']);
  assert.deepEqual(plan.targets[0]!.orderLinks.map(o => o.orderId), ['ORD-03']);
  // The simulator is still configured to fail CUS-02; scope correctness must
  // preserve that unresolved follow-up rather than imply completion.
  const resent = f.send(); assert.equal(resent.route, 'followUp');
  const next = f.communication.assess({ ...f.caller(), ...f.communication.load(f.caller()) }).bPlan;
  assert.equal(next.route, 'followUp', JSON.stringify(next)); assert.deepEqual('targets' in next ? next.targets : [], []);
  const saved = f.store.listRecords(f.caller().incidentId, 'notificationAttempt'); assert.equal(saved.length, 3);
  for (const old of attempts) assert.deepEqual(saved.find(a => a.recordId === old.recordId), old);
  assert.equal(f.store.readCase(f.caller().incidentId)!.links.some(l => l.sourceRecordId === 'A-REINVESTIGATION' && l.targetRecordId === workRef && l.relation === 'fulfilsWork'), true);
});

test('newly affected customers require a separate review decision before any scoped repeat sends', t => {
  const f = fixture(t, true); f.follow(f.send()); returnFromA(f, true, true);
  const plan = f.communication.assess({ ...f.caller(), ...f.communication.load(f.caller()) }).bPlan;
  assert.equal(plan.route, 'review', JSON.stringify(plan));
  if (!('targets' in plan)) throw new Error('Expected assessed plan');
  assert.deepEqual(plan.targets, []); assert.equal(plan.communicationChecked, true); assert.equal(plan.communicationComplete, false);
  assert.deepEqual((plan as unknown as { scopeDecisionRequired: { customerIds: string[] } }).scopeDecisionRequired.customerIds, ['CUS-03']);
  assert.equal(f.submit('closed').result.route, 'correct');
  assert.equal(f.submit('communication', 'Approve this updated scope.\nRecipients: CUS-02,CUS-03').result.route, 'communication');
  const authorised = f.communication.assess({ ...f.caller(), ...f.communication.load(f.caller()) }).bPlan;
  assert.equal(authorised.route, 'prepare'); if (authorised.route === 'prepare') assert.deepEqual(authorised.targets.map(r => r.customerId), ['CUS-02', 'CUS-03']);
});

test('accepted sending completes the demo sending step and supports an authorised persisted closure without inventing contact', t => {
  const f = fixture(t); assert.equal(f.send().route, 'review');
  const plan = f.communication.assess({ ...f.caller(), ...f.communication.load(f.caller()) }).bPlan;
  assert.equal(plan.route, 'review'); if (!('communicationComplete' in plan)) throw new Error('Expected plan');
  assert.equal(plan.communicationComplete, true); assert.deepEqual(plan.acceptedWithoutContact, ['CUS-01', 'CUS-02']);
  assert.deepEqual(f.caller().handover.outstandingActions, ['authorisedReview']);
  const request = f.submit('closed'); assert.equal(request.result.route, 'return', JSON.stringify(request.result));
  if (request.result.route !== 'return' || request.result.result.action !== 'closed') return;
  const record = f.store.listRecords(f.caller().incidentId, 'reviewDecision')[0]!;
  assert.equal(record.recordId, request.result.result.authorisedReviewId); assert.equal(record.data.requiredActionsComplete, true);
  assert.equal((record.data.policy as JsonObject).policyId, 'local-review-accepted-demo-v1');
  assert.equal(f.caller().state, 'open'); assert.equal(f.store.listRecords(f.caller().incidentId, 'followUp').length, 0);
  assert.deepEqual(f.review.review(request.value, request.completion).bReview, request.result);
  assert.equal(f.store.listRecords(f.caller().incidentId, 'reviewDecision').length, 1);
});

test('a failed notice and unresolved recorded follow-up block closure under the accepted-sending demo policy', t => {
  const f = fixture(t, true); const sent = f.send(); assert.equal(sent.route, 'followUp');
  assert.equal(f.submit('closed').result.route, 'correct'); f.follow(sent);
  assert.equal(f.submit('closed').result.route, 'correct');
  assert.equal(f.store.listRecords(f.caller().incidentId, 'reviewDecision').length, 0);
  assert.ok(f.caller().handover.outstandingActions.includes('followUp'));
});

test('an accepted targeted resend retains earlier unresolved follow-up until matching contact evidence resolves it', t => {
  const f = fixture(t, true); f.follow(f.send()); returnFromA(f, true);
  const input = f.caller(); const bPlan = f.communication.assess({ ...input, ...f.communication.load(input) }).bPlan;
  const draft: JsonObject = { messageSummary: 'Updated fictional concern advice.', notificationChannel: 'email' };
  const accepted = new NotificationWorkers(f.store, f.adapter, notification);
  const sent = accepted.send({ ...input, bPlan, bMessageDraft: draft }, f.proof('PrepareCommunication', draft)).bSend;
  assert.equal(sent.route, 'followUp', JSON.stringify(sent));
  if (sent.route !== 'followUp' || !sent.followUpContext) throw new Error('Expected retained follow-up');
  const attempt = f.store.listRecords(input.incidentId, 'notificationAttempt').find(a => a.recordId === sent.followUpContext!.priorAttemptRef)!;
  assert.equal(attempt.data.status, 'failed'); assert.equal(f.submit('closed').result.route, 'correct');
  const current = f.caller();
  f.store.saveChange({ incidentId: current.incidentId, expectedRevision: current.incidentRevision, owner: 'B',
    operationId: 'FICTIONAL-CONTACT-EVIDENCE', changeKind: 'fictionalContactPrerequisite', records: [{ recordId: 'CONTACT-RESOLUTION', kind: 'followUp',
      data: { evidenceType: 'customerContact', customerId: attempt.data.customerId!, concernKey: attempt.data.concernKey!, orderIds: attempt.data.orderIds! } }] });
  const submission: JsonObject = { followUpAction: 'manualContact', followUpOutcome: 'contactEvidenced',
    followUpReason: 'Explicit fictional contact evidence resolves the earlier failed notice.', followUpEvidenceRef: 'CONTACT-RESOLUTION' };
  const completion = { ...f.proof('FollowUpContact', submission), recipientRef: sent.followUpContext.recipientRef, priorAttemptRef: sent.followUpContext.priorAttemptRef };
  const resolved = accepted.followUp({ ...f.caller(), bFollowUpContext: sent.followUpContext, bFollowUpSubmission: submission }, completion).bFollowUp;
  assert.equal(resolved.route, 'review', JSON.stringify(resolved)); assert.deepEqual(f.caller().handover.outstandingActions, ['authorisedReview']);
  assert.equal(f.submit('closed').result.route, 'return');
  assert.equal(f.store.listRecords(input.incidentId, 'notificationAttempt').length, 3);
});

test('notification/review completion policies cannot be mixed', () => {
  const strictNotification = parseDemoPolicy(read('notification-demo.json')); const strictReview = parseReviewPolicy(read('review-demo.json'));
  assertMatchingPolicies(notification, reviewPolicy); assertMatchingPolicies(strictNotification, strictReview);
  assert.throws(() => assertMatchingPolicies(notification, strictReview), /must match/);
  assert.throws(() => assertMatchingPolicies(strictNotification, reviewPolicy), /must match/);
  assert.throws(() => parseDemoPolicy({ ...notification, policyId: 'local-notification-rehearsal-v1' }));
  assert.throws(() => parseReviewPolicy({ ...reviewPolicy, policyId: 'local-review-rehearsal-v1' }));
});

test('accepted sending still requires an authenticated authorised reviewer', t => {
  const f = fixture(t); f.send();
  const bEvidence = f.review.assemble(f.caller()).bEvidence; assert.equal(bEvidence.status, 'ready');
  const submission: JsonObject = { reviewDecision: 'closed', reviewReason: 'Fictional closure.', requestedWork: null };
  const completion = { ...f.proof('AuthorisedReview', submission), actorId: 'not-authorised', reviewContext: (bEvidence as ReadyEvidence).reviewContext };
  const result = f.review.review({ ...f.caller(), bEvidence, bReviewSubmission: submission }, completion).bReview;
  assert.equal(result.route, 'recover'); assert.equal(f.store.listRecords(f.caller().incidentId, 'reviewDecision').length, 0);
});

test('an interrupted frozen notification batch cannot silently switch completion policy', t => {
  const f = fixture(t); const input = f.caller();
  const bPlan = f.communication.assess({ ...input, ...f.communication.load(input) }).bPlan;
  const draft: JsonObject = { messageSummary: 'Fictional concern advice.', notificationChannel: 'email' };
  const completion = f.proof('PrepareCommunication', draft); const value = { ...input, bPlan, bMessageDraft: draft };
  const strict = new NotificationWorkers(f.store, f.adapter, parseDemoPolicy(read('notification-demo.json')), { 'CUS-01': 'serviceUnavailable' });
  assert.equal(strict.send(value, completion).bSend.route, 'recover');
  const revision = f.caller().incidentRevision;
  const switched = f.notifications.send(value, completion).bSend;
  assert.equal(switched.route, 'recover'); if (switched.route === 'recover') assert.equal(switched.diagnosticCode, 'operationConflict');
  assert.equal(f.caller().incidentRevision, revision); assert.equal(f.store.listRecords(input.incidentId, 'notificationAttempt').length, 0);
});

test('malformed saved contact actions cannot resolve failed sending through type coercion', t => {
  const f = fixture(t, true); f.follow(f.send());
  const attempt = f.store.listRecords(f.caller().incidentId, 'notificationAttempt').find(a => a.data.status === 'failed')!;
  const current = f.caller();
  f.store.saveChange({ incidentId: current.incidentId, expectedRevision: current.incidentRevision, owner: 'B', operationId: 'MALFORMED-CONTACT', changeKind: 'testMalformedEvidence', records: [
    { recordId: 'MALFORMED-EVIDENCE', kind: 'followUp', data: { evidenceType: 'customerContact', customerId: attempt.data.customerId!, concernKey: attempt.data.concernKey!, orderIds: attempt.data.orderIds! } },
    { recordId: 'MALFORMED-FOLLOW', kind: 'followUp', data: { customerId: attempt.data.customerId!, followUpAction: ['manualContact'], followUpOutcome: 'contactEvidenced', followUpEvidenceRef: 'MALFORMED-EVIDENCE' },
      links: [{ targetRecordId: attempt.recordId, relation: 'priorAttempt' }, { targetRecordId: 'MALFORMED-EVIDENCE', relation: 'contactEvidence' }] },
  ] });
  assert.equal(f.submit('closed').result.route, 'correct'); assert.equal(f.store.listRecords(current.incidentId, 'reviewDecision').length, 0);
});
