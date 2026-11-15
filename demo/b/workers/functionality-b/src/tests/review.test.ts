import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';
import { test } from 'node:test';
import { PROJECT_ROOT } from '../config.js';
import { createDemoDatabase } from '../seed-database.js';
import { CaseStore, openDatabase, type NewRecord } from '../storage.js';
import { CommunicationWorkers } from '../communication-workers.js';
import { NotificationAdapter } from '../notification-adapter.js';
import { NotificationWorkers } from '../notification-workers.js';
import { parseDemoPolicy } from '../notification-policy.js';
import { parseReviewPolicy, readReviewPolicy } from '../review-policy.js';
import { ReviewWorkers, type ReadyEvidence, type ReviewResult } from '../review-workers.js';
import type { HandoverInput, JsonObject } from '../case-data.js';
import type { OperatorCompletion } from '../operator-completion.js';

const policy = parseReviewPolicy(JSON.parse(readFileSync(resolve(PROJECT_ROOT, 'runtime/review-demo.json'), 'utf8')));
const notificationPolicy = parseDemoPolicy(JSON.parse(readFileSync(resolve(PROJECT_ROOT, 'runtime/notification-demo.json'), 'utf8')));
function setup(t: { after(fn: () => void): void }, profile = 'no-matches') {
  const dir = mkdtempSync(resolve(tmpdir(), 'brfn-review-')); const path = resolve(dir, 'brfn-demo.sqlite');
  createDemoDatabase(path, profile); const store = new CaseStore(path); const adapter = new NotificationAdapter(path);
  const communication = new CommunicationWorkers(store); const review = new ReviewWorkers(store, policy);
  t.after(() => { adapter.close(); store.close(); rmSync(dir, { recursive: true }); });
  const original = JSON.parse(readFileSync(resolve(PROJECT_ROOT, `examples/functionality-b/handover-inputs/${profile}.json`), 'utf8')) as HandoverInput;
  if (profile === 'no-matches') {
    const bPlan = communication.assess({ ...original, ...communication.load(original) }).bPlan;
    assert.equal(communication.recordNoRecipients({ ...original, bPlan }).bZero.status, 'saved');
  }
  const caller = () => store.getIncident(original.incidentId)!;
  const evidence = (): ReadyEvidence => {
    const e = review.assemble(caller()).bEvidence; assert.equal(e.status, 'ready', JSON.stringify(e)); return e as ReadyEvidence;
  };
  const submit = (decision: string, requestedWork: string | null = null, key = '3003', edits: JsonObject = {}) => {
    const input = caller(); const s: JsonObject = { reviewDecision: decision, reviewReason: 'Fictional reviewer decision with a recorded reason.', requestedWork, ...edits };
    const proof: OperatorCompletion = { actorId: 'demo', auditLogKey: `1-${key}`, timestamp: new Date().toISOString(), processInstanceKey: '1001',
      elementInstanceKey: '1002', userTaskKey: key, elementId: 'AuthorisedReview', incidentId: input.incidentId, incidentRevision: input.incidentRevision, submission: s };
    const bEvidence = evidence(); proof.reviewContext = bEvidence.reviewContext;
    return { value: { ...input, bEvidence, bReviewSubmission: s }, proof };
  };
  return { path, store, adapter, communication, review, caller, evidence, submit, original };
}
function returned(result: ReviewResult) {
  assert.equal(result.route, 'return', JSON.stringify(result));
  return result as Extract<ReviewResult, { route: 'return' }>;
}
function seedContacts(f: ReturnType<typeof setup>) {
  const caller = f.caller(); const records: NewRecord[] = [];
  for (const a of f.store.listRecords(caller.incidentId, 'notificationAttempt')) {
    const evidenceId = `FICTIONAL-CONTACT-${a.recordId}`; const followId = `FICTIONAL-FOLLOW-${a.recordId}`;
    records.push({ recordId: evidenceId, kind: 'followUp', data: { fictionalSeed: true, evidenceType: 'customerContact', customerId: a.data.customerId!,
      concernKey: a.data.concernKey!, orderIds: a.data.orderIds!, description: 'Explicit fictional prior-contact prerequisite, not a live send result.' } });
    records.push({ recordId: followId, kind: 'followUp', data: { fictionalSeed: true, followUpAction: 'manualContact', followUpOutcome: 'contactEvidenced',
      customerId: a.data.customerId!, followUpEvidenceRef: evidenceId }, links: [{ targetRecordId: a.recordId, relation: 'priorAttempt' },
      { targetRecordId: evidenceId, relation: 'contactEvidence' }] });
  }
  f.store.saveChange({ incidentId: caller.incidentId, expectedRevision: caller.incidentRevision, operationId: 'explicit-fictional-contact-fixture',
    owner: 'B', changeKind: 'fictionalPriorContactPrerequisite', records });
}

test('review context is built from saved records, actual listing, orders and prior outcomes', t => {
  const f = setup(t, 'review-only'); const e = f.evidence();
  assert.equal(e.reviewedRevision, 3); assert.equal(e.reviewContext.saleStatus, 'suspended');
  assert.equal(e.reviewContext.affectedOrderRefs, 'ORD-01, ORD-02, ORD-03');
  assert.match(e.reviewContext.contactOutcomes, /accepted \(not proof of contact\)/);
  assert.ok(e.closureBlockers.some(s => s.includes('CUS-01/ORD-01')));
  assert.equal(f.store.listRecords(f.caller().incidentId, 'reviewDecision').length, 0);
});

test('confirmed saved zero authorises closure atomically and returns a persisted reference, leaving A to close', t => {
  const f = setup(t); const request = f.submit('closed');
  const result = returned(f.review.review(request.value, request.proof).bReview);
  assert.equal(result.savedRevision, 5); assert.equal(result.result.action, 'closed'); assert.equal(result.requiredActionsComplete, true);
  const record = f.store.listRecords(f.caller().incidentId, 'reviewDecision')[0]!;
  assert.equal(record.revision, 5); assert.equal(record.data.reviewerId, 'demo');
  if (result.result.action === 'closed') assert.equal(record.recordId, result.result.authorisedReviewId);
  assert.equal(record.data.status, 'authorisedPendingAVerification');
  assert.equal(f.caller().state, 'open'); assert.deepEqual(f.caller().handover.outstandingActions, []);
  assert.deepEqual(f.review.review(request.value, request.proof).bReview, result, 'completion retry does not save twice');
  assert.equal(f.store.listRecords(f.caller().incidentId, 'reviewDecision').length, 1);
});

test('explicit fictional contact evidence supports review while acceptance alone cannot', t => {
  const f = setup(t, 'review-only');
  const blocked = f.submit('closed'); assert.equal(f.review.review(blocked.value, blocked.proof).bReview.route, 'correct');
  seedContacts(f); const ready = f.submit('closed', null, '3004');
  assert.equal(returned(f.review.review(ready.value, ready.proof).bReview).result.action, 'closed');
});

test('unauthorised or wrong-scope reviewer cannot save a decision', t => {
  const f = setup(t); const r = f.submit('closed');
  for (const change of [{ actorId: 'unapproved' }, { incidentId: 'OTHER' }, { incidentRevision: 1 }, { auditLogKey: '' }, { elementId: 'PrepareCommunication' as const }]) {
    assert.equal(f.review.review(r.value, { ...r.proof, ...change }).bReview.route, 'recover');
  }
  assert.equal(f.caller().incidentRevision, 4); assert.equal(f.store.listRecords(f.caller().incidentId, 'reviewDecision').length, 0);
});

test('missing reason, invalid decision, spoofed completion flags and ambiguous combined work return correction without writes', t => {
  const f = setup(t);
  const variants: [string, string | null, JsonObject][] = [ ['closed', null, { reviewReason: ' ' }], ['wrong', null, {}],
    ['closed', null, { requiredActionsComplete: true }], ['both', 'Do more work', {}], ['investigate', ' ', {}] ];
  for (const [decision, work, edits] of variants) {
    const r = f.submit(decision, work, '3003', edits); const result = f.review.review(r.value, r.proof).bReview;
    assert.equal(result.route, 'correct');
    if (result.route === 'correct') {
      const next = f.review.assemble({ ...f.caller(), bReview: result }).bEvidence;
      assert.equal(next.status, 'ready'); if (next.status === 'ready') assert.equal(next.reviewContext.reviewFeedback, result.feedback);
    }
  }
  assert.equal(f.caller().incidentRevision, 4);
});

test('investigation and combined decisions persist matching further-work references and ordered work', t => {
  for (const decision of ['investigate', 'both'] as const) {
    const f = setup(t); const r = f.submit(decision, decision === 'both' ? 'Investigation: Recheck producer evidence.\nCommunication: Explain updated findings.' : 'Recheck producer evidence.');
    const result = returned(f.review.review(r.value, r.proof).bReview); assert.equal(result.result.action, decision);
    const work = f.store.listRecords(f.caller().incidentId, 'furtherWork')[0]!;
    assert.equal(work.recordId, result.result.furtherWorkRef);
    assert.equal(work.revision, result.savedRevision);
    assert.deepEqual(work.data.executionOrder, decision === 'both' ? ['investigation', 'communication'] : ['investigation']);
    assert.equal(f.caller().state, 'open');
  }
});

test('communication-only saves work then re-assesses even with original reviewOnly and older bLoad', t => {
  const f = setup(t, 'review-only'); const oldLoad = f.communication.load(f.caller()); const r = f.submit('communication', 'Send clarified instructions.\nRecipients: CUS-02');
  const result = f.review.review(r.value, r.proof).bReview; assert.equal(result.route, 'communication'); assert.ok(!('result' in result));
  const plan = f.communication.assess({ ...f.caller(), ...oldLoad }).bPlan;
  assert.equal(plan.route, 'prepare');
  if (plan.route === 'prepare') { assert.deepEqual(plan.targets.map(target => target.customerId), ['CUS-02']); assert.ok(plan.workRequestRef); }
  assert.equal(f.store.listRecords(f.caller().incidentId, 'notificationAttempt').length, 2);
});

test('a requested communication round creates distinct operations without resending the other successful customer', t => {
  const f = setup(t, 'review-only'); const r = f.submit('communication', 'Send clarified instructions.\nRecipients: CUS-02');
  f.review.review(r.value, r.proof);
  const caller = f.caller(); const plan = f.communication.assess({ ...caller, ...f.communication.load(caller) }).bPlan;
  const draft = { messageSummary: 'Please follow these clarified fictional instructions.', notificationChannel: 'email' };
  const proof: OperatorCompletion = { ...r.proof, userTaskKey: '4003', auditLogKey: '1-4003', elementId: 'PrepareCommunication',
    incidentRevision: caller.incidentRevision, submission: draft };
  const send = new NotificationWorkers(f.store, f.adapter, notificationPolicy).send({ ...caller, bPlan: plan, bMessageDraft: draft }, proof).bSend;
  assert.equal(send.route, 'review', JSON.stringify(send));
  assert.equal(f.store.listRecords(caller.incidentId, 'notificationAttempt').filter(a => a.data.customerId === 'CUS-01').length, 1);
  assert.equal(f.store.listRecords(caller.incidentId, 'notificationAttempt').filter(a => a.data.customerId === 'CUS-02').length, 2);
  const next = f.communication.assess({ ...f.caller(), ...f.communication.load(f.caller()) }).bPlan;
  assert.equal(next.route, 'review');
});

test('combined work cannot communicate before A fulfils the linked investigation; the next visit keeps prior outcomes', t => {
  const f = setup(t, 'review-only'); const r = f.submit('both', 'Investigation: Recheck the batch.\nCommunication: Clarify the advice.\nRecipients: CUS-02');
  const result = returned(f.review.review(r.value, r.proof).bReview); assert.equal(result.result.action, 'both');
  const blocked = f.communication.assess({ ...f.caller(), ...f.communication.load(f.caller()) }).bPlan;
  assert.equal(blocked.route, 'failed');
  const work = f.store.listRecords(f.caller().incidentId, 'furtherWork')[0]!;
  const caller = f.caller();
  f.store.saveChange({ incidentId: caller.incidentId, expectedRevision: caller.incidentRevision, operationId: 'A-fulfils-investigation', owner: 'A', changeKind: 'investigation',
    handover: { ...caller.handover, outstandingActions: caller.handover.outstandingActions.filter(a => a !== 'investigation') }, records: [
      { recordId: 'A-REINVESTIGATION', kind: 'investigation', data: { riskFinding: caller.handover.riskFinding, findings: caller.handover.findings },
        links: [{ targetRecordId: work.recordId, relation: 'fulfilsWork' }] }] });
  const next = f.communication.assess({ ...f.caller(), ...f.communication.load(f.caller()) }).bPlan;
  assert.equal(next.route, 'prepare'); if (next.route === 'prepare') assert.deepEqual(next.targets.map(a => a.customerId), ['CUS-02']);
  assert.equal(f.store.listRecords(caller.incidentId, 'notificationAttempt').length, 2);
});

test('current revision and fingerprint are checked independently of the submitted completion flags', t => {
  const f = setup(t); const request = f.submit('closed');
  f.store.saveChange({ incidentId: f.caller().incidentId, expectedRevision: 4, operationId: 'changed', owner: 'A', changeKind: 'test', records: [] });
  assert.equal(f.review.review(request.value, request.proof).bReview.route, 'recover');
  const fresh = f.submit('closed'); fresh.value.bEvidence.fingerprint = 'FORGED';
  assert.equal(f.review.review(fresh.value, fresh.proof).bReview.route, 'recover');
  assert.equal(f.store.listRecords(f.caller().incidentId, 'reviewDecision').length, 0);
});

test('journal changes between assembly and save are detected inside the write transaction', t => {
  const f = setup(t); const r = f.submit('closed'); const originalSave = f.store.saveChange.bind(f.store);
  f.store.saveChange = (change, validate) => {
    assert.throws(() => f.adapter.invoke({ operationId: 'RACING-UNKNOWN', incidentId: f.caller().incidentId, customerId: 'CUS-01', orderIds: ['ORD-01'],
      intendedAttempt: 1, channel: 'email', destination: 'customer01@brfn.example', message: { version: 'v1', purpose: 'incidentConcern', subject: 'Fictional', body: 'Fictional' } }, 'acceptanceUnknown'));
    return originalSave(change, validate);
  };
  assert.equal(f.review.review(r.value, r.proof).bReview.route, 'recover');
  assert.equal(f.caller().incidentRevision, 4); assert.equal(f.store.listRecords(f.caller().incidentId, 'reviewDecision').length, 0);
});

test('transaction validation excludes journal writers and rolls back on validation failure', t => {
  const f = setup(t); const other = openDatabase(f.path); other.exec('PRAGMA busy_timeout = 0');
  try {
    assert.throws(() => f.store.saveChange({ incidentId: f.caller().incidentId, expectedRevision: 4, operationId: 'guarded', owner: 'B', changeKind: 'test', records: [] }, snapshot => {
      assert.equal(snapshot.incident.incidentRevision, 4);
      assert.throws(() => other.prepare('INSERT INTO notification_operations VALUES (?, ?, ?, ?, NULL, ?)').run('CONCURRENT', snapshot.incident.incidentId, '{}', 'prepared', new Date().toISOString()), /locked/);
      throw new Error('rejected inside transaction');
    }), /rejected inside transaction/);
  } finally { other.close(); }
  assert.equal(f.caller().incidentRevision, 4);
});

test('unknown required actions, cleared findings and undetermined findings cannot authorise closure', t => {
  for (const variant of ['undetermined', 'unknownAction', 'noRisk']) {
    const profile = variant === 'undetermined' ? 'undetermined' : 'no-matches';
    const f = setup(t, profile);
    const caller = f.caller();
    if (variant === 'unknownAction') f.store.saveChange({ incidentId: caller.incidentId, expectedRevision: caller.incidentRevision, operationId: 'unknown-action', owner: 'B',
      changeKind: 'test', handover: { ...caller.handover, outstandingActions: [...caller.handover.outstandingActions, 'UnresolvedOwnerAction'] }, records: [] });
    if (variant === 'noRisk') f.store.saveChange({ incidentId: caller.incidentId, expectedRevision: caller.incidentRevision, operationId: 'cleared-finding', owner: 'A', changeKind: 'investigation',
      handover: { ...caller.handover, riskFinding: 'noRisk' }, records: [{ recordId: 'CLEARED-INVESTIGATION', kind: 'investigation',
        data: { riskFinding: 'noRisk', findings: caller.handover.findings } }] });
    const r = f.submit('closed'); assert.equal(f.review.review(r.value, r.proof).bReview.route, 'correct');
  }
});

test('review policy requires explicit local scope and an actual reviewer allowlist', () => {
  assert.throws(() => readReviewPolicy({})); assert.throws(() => parseReviewPolicy({ ...policy, reviewerIds: ['*'] }));
  assert.throws(() => parseReviewPolicy({ ...policy, groupBusinessPolicyAgreed: true }));
  assert.throws(() => parseReviewPolicy({ ...policy, reviewerIds: new Array(1) }));
});

test('review saves reject a changed actual Form display even when the submission and revision match', t => {
  const f = setup(t); const r = f.submit('closed');
  r.proof.reviewContext = { ...r.proof.reviewContext!, saleStatus: 'available' };
  assert.equal(f.review.review(r.value, r.proof).bReview.route, 'recover');
  assert.equal(f.store.listRecords(f.caller().incidentId, 'reviewDecision').length, 0);
});

test('communication-only zero-recipient work is saved once and returns to review without a sending loop', t => {
  const f = setup(t); const oldLoad = f.communication.load(f.caller());
  const r = f.submit('communication', 'Recheck whether anyone now needs the updated notice.');
  assert.equal(f.review.review(r.value, r.proof).bReview.route, 'communication');
  const caller = f.caller(); const bPlan = f.communication.assess({ ...caller, ...oldLoad }).bPlan;
  assert.equal(bPlan.route, 'zeroRecipients');
  const result = f.communication.recordNoRecipients({ ...caller, bPlan });
  assert.equal(result.bZero.status, 'saved');
  assert.deepEqual(f.communication.recordNoRecipients({ ...caller, bPlan }), result);
  const next = f.caller();
  assert.equal(f.communication.assess({ ...next, ...f.communication.load(next) }).bPlan.route, 'review');
  assert.deepEqual(f.evidence().closureBlockers, []);
  const closure = f.submit('closed', null, '3004');
  assert.equal(returned(f.review.review(closure.value, closure.proof).bReview).result.action, 'closed');
});

test('replacing unfinished communication carries its actions and recipients into the authorised new work', t => {
  const f = setup(t, 'review-only'); const first = f.submit('communication', 'Explain the initial advice.\nRecipients: CUS-01');
  assert.equal(f.review.review(first.value, first.proof).bReview.route, 'communication');
  const second = f.submit('communication', 'Explain the revised advice.\nRecipients: CUS-02', '3004');
  assert.equal(f.review.review(second.value, second.proof).bReview.route, 'communication');
  const work = f.store.listRecords(f.caller().incidentId, 'furtherWork');
  assert.deepEqual(work[1]!.data.carriedForwardWorkRefs, [work[0]!.recordId]);
  assert.deepEqual(work[1]!.data.communicationTargetIds, ['CUS-01', 'CUS-02']);
  assert.equal((work[1]!.data.communicationActions as string[]).length, 2);
  const plan = f.communication.assess({ ...f.caller(), ...f.communication.load(f.caller()) }).bPlan;
  assert.equal(plan.route, 'prepare');
  if (plan.route === 'prepare') assert.deepEqual(plan.targets.map(r => r.customerId), ['CUS-01', 'CUS-02']);
});
