import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';
import { test } from 'node:test';
import { PROJECT_ROOT } from '../config.js';
import { createDemoDatabase } from '../seed-database.js';
import { CaseStore, openDatabase, type NewRecord } from '../storage.js';
import { CommunicationWorkers, type Plan } from '../communication-workers.js';
import { concernKey } from '../communication-data.js';
import type { HandoverInput } from '../case-data.js';

function setup(t: { after(fn: () => void): void }, profile = 'confirmed') {
  const dir = mkdtempSync(resolve(tmpdir(), 'brfn-communication-'));
  const path = resolve(dir, 'brfn-demo.sqlite');
  createDemoDatabase(path, profile);
  const store = new CaseStore(path); const workers = new CommunicationWorkers(store);
  t.after(() => { store.close(); rmSync(dir, { recursive: true }); });
  const caller = JSON.parse(readFileSync(resolve(PROJECT_ROOT, `examples/functionality-b/handover-inputs/${profile}.json`), 'utf8')) as HandoverInput;
  const assess = (value: HandoverInput = caller) => workers.assess({ ...value, ...workers.load(value) }).bPlan;
  return { path, store, workers, caller, assess };
}
function good(plan: ReturnType<CommunicationWorkers['assess']>['bPlan']): Plan {
  assert.notEqual(plan.route, 'failed', JSON.stringify(plan));
  return plan as Plan;
}
function refresh(store: CaseStore, caller: HandoverInput): HandoverInput {
  const saved = store.getIncident(caller.incidentId)!;
  return { incidentId: saved.incidentId, incidentRevision: saved.incidentRevision, handoverMode: caller.handoverMode, handover: saved.handover };
}
function prior(store: CaseStore, caller: HandoverInput, statuses: ('accepted' | 'failed' | 'unknown')[]) {
  const resultsId = 'RESULTS-PRIOR';
  const records: NewRecord[] = [{ recordId: resultsId, kind: 'notificationResults', data: { productId: caller.handover.productId } }];
  statuses.forEach((status, i) => {
    records.push({ recordId: `ATTEMPT-${i}`, kind: 'notificationAttempt', data: { customerId: `CUS-0${i + 1}`,
      orderIds: i === 0 ? ['ORD-01', 'ORD-02'] : ['ORD-03'], operationId: `OP-${i}`, concernKey: concernKey(caller.handover),
      purpose: 'incidentConcern', intendedAttempt: 1, status, reason: status === 'failed' ? 'Fictional mailbox rejected.' : null },
      links: [{ targetRecordId: resultsId, relation: 'notificationResults' }] });
  });
  store.saveChange({ incidentId: caller.incidentId, expectedRevision: caller.incidentRevision, operationId: 'save-prior', owner: 'B',
    changeKind: 'testPriorHistory', handover: { ...caller.handover, notificationResultsRef: resultsId }, records });
  return refresh(store, caller);
}

test('load returns the saved snapshot and validates invalid, missing, stale and mismatched inputs', t => {
  const { workers, caller } = setup(t);
  assert.equal(workers.load(caller).bLoad.status, 'loaded');
  assert.equal(workers.load({ ...caller, incidentRevision: '3' }).bLoad.status, 'invalidInput');
  assert.equal(workers.load({ ...caller, incidentId: 'MISSING' }).bLoad.status, 'missingIncident');
  assert.equal(workers.load({ ...caller, incidentRevision: 2 }).bLoad.status, 'stale');
  const mismatch = workers.load({ ...caller, handover: { ...caller.handover, riskFinding: 'noRisk' } }).bLoad;
  assert.equal(mismatch.status, 'failed');
  assert.equal(mismatch.diagnosticCode, 'snapshotMismatch');
});

test('confirmed targets group two customers with every order and exclude the unrelated same-producer purchase', t => {
  const { assess, store, caller } = setup(t);
  const plan = good(assess());
  assert.equal(plan.route, 'prepare');
  assert.deepEqual(plan.recipients.map(r => [r.customerId, r.orderLinks.map(l => l.orderId)]), [
    ['CUS-01', ['ORD-01', 'ORD-02']], ['CUS-02', ['ORD-03']] ]);
  assert.equal(plan.prepareContext?.recipientCount, 2);
  assert.equal(plan.prepareContext?.targetOrderRefs, 'ORD-01, ORD-02, ORD-03');
  assert.equal(plan.prepareContext?.concernStatus, 'Confirmed concern');
  assert.ok(plan.messageOperationRef);
  assert.equal(store.getIncident(caller.incidentId)?.incidentRevision, 3, 'planning is read-only');
  assert.equal(store.listRecords(caller.incidentId, 'notificationAttempt').length, 0);
});

test('permuting and repeating identical order links preserves recipients and operation identities', t => {
  const { assess, caller } = setup(t);
  const baseline = good(assess()); const [a, b, c] = caller.handover.orderLinks;
  for (const links of [[a, b, c], [a, c, b], [b, a, c], [b, c, a], [c, a, b], [c, b, a]]) {
    const plan = good(assess({ ...caller, handover: { ...caller.handover, orderLinks: [...links, ...links] as HandoverInput['handover']['orderLinks'] } }));
    assert.deepEqual(plan.targets, baseline.targets); assert.equal(plan.messageOperationRef, baseline.messageOperationRef);
  }
  const conflict = assess({ ...caller, handover: { ...caller.handover, orderLinks: [...caller.handover.orderLinks, { orderId: 'ORD-01', fulfilmentStatus: null }] } });
  assert.equal(conflict.route, 'failed');
});

test('both handover modes assess unsent communication; an undetermined concern remains suspected', t => {
  const { assess, caller } = setup(t, 'undetermined');
  for (const handoverMode of ['reviewOnly', 'communicationAndReview'] as const) {
    const plan = good(assess({ ...caller, handoverMode }));
    assert.equal(plan.route, 'prepare'); assert.equal(plan.prepareContext?.concernStatus, 'Suspected concern');
    assert.ok(plan.pendingWork.includes('investigation')); assert.equal(plan.communicationComplete, false);
  }
});

for (const profile of ['lookup-failed', 'lookup-not-run']) test(`${profile} cannot become a successful empty result`, t => {
  const { workers, caller, assess, store } = setup(t, profile);
  assert.equal(workers.load(caller).bLoad.status, 'loaded');
  const plan = assess(); assert.equal(plan.route, 'failed');
  if (plan.route === 'failed') assert.equal(plan.diagnosticCode, profile === 'lookup-failed' ? 'lookupFailed' : 'lookupNotRun');
  assert.equal(workers.recordNoRecipients({ ...caller, bPlan: { route: 'zeroRecipients', incidentId: caller.incidentId, assessedRevision: 3 } }).bZero.status, 'failed');
  assert.equal(store.getIncident(caller.incidentId)?.incidentRevision, 3);
});

test('successful empty assessment saves once, links the lookup and advances revision before reporting success', t => {
  const { store, workers, caller, assess } = setup(t, 'no-matches');
  const plan = good(assess()); assert.equal(plan.route, 'zeroRecipients');
  assert.equal(plan.criteria.lookupStatus, 'noMatches'); assert.deepEqual(plan.targets, []);
  const value = { ...caller, bPlan: plan };
  const first = workers.recordNoRecipients(value).bZero;
  assert.equal(first.status, 'saved');
  if (first.status === 'saved') {
    assert.equal(first.savedRevision, 4);
    assert.equal(store.listRecords(caller.incidentId, 'notificationResults')[0]?.recordId, first.lookupRef);
  }
  assert.deepEqual(workers.recordNoRecipients(value).bZero, first, 'job completion retry reuses the saved result');
  assert.equal(store.getIncident(caller.incidentId)?.incidentRevision, 4);
  assert.equal(store.listRecords(caller.incidentId, 'notificationResults').length, 1);
  assert.equal(store.listRecords(caller.incidentId, 'notificationAttempt').length, 0);
  const saved = store.readCase(caller.incidentId)!;
  assert.ok(saved.links.some(l => l.relation === 'basedOnLookup' && l.targetRecordId === plan.criteria.lookupEvidenceRef));
  assert.ok(!saved.incident.handover.outstandingActions.includes('customerCommunication'));
  assert.ok(saved.incident.handover.outstandingActions.includes('authorisedReview'));
  const next = good(assess(refresh(store, caller)));
  assert.equal(next.route, 'review'); assert.equal(next.communicationChecked, true); assert.equal(next.communicationComplete, true);
});

test('forged zero plans and stale new saves do not write; old replay cannot claim a later case revision', t => {
  const { store, workers, caller, assess } = setup(t, 'no-matches');
  const plan = good(assess());
  assert.equal(workers.recordNoRecipients({ ...caller, bPlan: { ...plan, criteria: { ...plan.criteria, productId: 'PROD-OTHER' } } }).bZero.status, 'failed');
  assert.equal(store.getIncident(caller.incidentId)?.incidentRevision, 3);
  workers.recordNoRecipients({ ...caller, bPlan: plan });
  store.saveChange({ incidentId: caller.incidentId, expectedRevision: 4, owner: 'B', operationId: 'later', changeKind: 'laterWork', records: [] });
  const replay = workers.recordNoRecipients({ ...caller, bPlan: plan }).bZero;
  assert.equal(replay.status, 'failed');
  if (replay.status === 'failed') assert.equal(replay.diagnosticCode, 'staleRevision');
  assert.equal(store.getIncident(caller.incidentId)?.incidentRevision, 5);
});

test('missing prior results or orphaned prior history fails closed', t => {
  const { store, workers, caller } = setup(t);
  const result = workers.load({ ...caller, handover: { ...caller.handover, notificationResultsRef: 'MISSING' } }).bLoad;
  assert.equal(result.status, 'failed');
  store.saveChange({ incidentId: caller.incidentId, expectedRevision: 3, operationId: 'orphan-results', owner: 'B', changeKind: 'test',
    handover: { ...caller.handover, notificationResultsRef: 'ORPHAN' }, records: [{ recordId: 'ORPHAN', kind: 'notificationResults', data: {} }] });
  assert.equal(workers.load(refresh(store, caller)).bLoad.status, 'failed');
});

test('review-only prior acceptance suppresses repeat sends without claiming contact or closure', t => {
  const { workers, caller, assess } = setup(t, 'review-only');
  const loaded = workers.load(caller).bLoad; assert.equal(loaded.status, 'loaded');
  if (loaded.status === 'loaded') assert.equal(loaded.priorAttemptCount, 2);
  const plan = good(assess()); assert.equal(plan.route, 'review');
  assert.equal(plan.communicationChecked, true); assert.equal(plan.communicationComplete, false);
  assert.deepEqual(plan.targets, []); assert.deepEqual(plan.acceptedWithoutContact, ['CUS-01', 'CUS-02']);
  assert.ok(plan.pendingWork.includes('contactCompletionPolicy'));
});

test('mixed history preserves the accepted customer and offers follow-up for the failed customer only, including reviewOnly', t => {
  const { store, caller, assess } = setup(t);
  const current = prior(store, caller, ['accepted', 'failed']);
  const plan = good(assess({ ...current, handoverMode: 'reviewOnly' }));
  assert.equal(plan.route, 'followUp'); assert.deepEqual(plan.targets, []);
  assert.deepEqual(plan.followUpTargets.map(t => t.customerId), ['CUS-02']);
  assert.equal(plan.followUpContext?.priorAttemptRef, 'ATTEMPT-1');
  assert.equal(plan.followUpContext?.recipientRef, 'CUS-02');
  assert.equal(store.listRecords(caller.incidentId, 'notificationAttempt').length, 2);
});

test('uncertain acceptance requires reconciliation rather than a fresh send identity', t => {
  const { store, caller, assess } = setup(t);
  const plan = assess(prior(store, caller, ['unknown']));
  assert.equal(plan.route, 'failed');
  if (plan.route === 'failed') assert.equal(plan.diagnosticCode, 'acceptanceUnresolved');
});

test('updated findings cannot bypass uncertain acceptance under an earlier concern key', t => {
  const { store, caller, assess } = setup(t);
  const saved = prior(store, caller, ['unknown']);
  store.saveChange({ incidentId: caller.incidentId, expectedRevision: 4, owner: 'A', operationId: 'changed-uncertain-case', changeKind: 'investigation',
    handover: { ...saved.handover, findings: 'New investigation text must not hide an uncertain earlier acceptance.' }, records: [] });
  const result = assess(refresh(store, caller)); assert.equal(result.route, 'failed');
  if (result.route === 'failed') assert.equal(result.diagnosticCode, 'acceptanceUnresolved');
});

test('a contact record for one order does not erase missing contact evidence for another order of the same customer', t => {
  const { store, caller, assess } = setup(t);
  const key = concernKey(caller.handover);
  store.saveChange({ incidentId: caller.incidentId, expectedRevision: 3, owner: 'B', operationId: 'split-history', changeKind: 'test', records: [
    { recordId: 'RESULTS', kind: 'notificationResults', data: {} },
    ...(['ORD-01', 'ORD-02', 'ORD-03']).map((orderId, i) => ({ recordId: `SPLIT-${i}`, kind: 'notificationAttempt' as const,
      data: { customerId: i === 2 ? 'CUS-02' : 'CUS-01', orderIds: [orderId], operationId: `SPLIT-OP-${i}`, concernKey: key,
        status: i === 1 ? 'failed' : 'accepted' }, links: [{ targetRecordId: 'RESULTS', relation: 'notificationResults' }] })),
  ] });
  store.saveChange({ incidentId: caller.incidentId, expectedRevision: 4, owner: 'B', operationId: 'contact-evidence', changeKind: 'test', records:
    [1, 2].map(i => ({ recordId: `CONTACT-${i}`, kind: 'followUp' as const,
      data: { customerId: i === 2 ? 'CUS-02' : 'CUS-01', evidenceType: 'customerContact', concernKey: key,
        orderIds: [i === 2 ? 'ORD-03' : 'ORD-02'], followUpAction: 'manualContact', followUpOutcome: 'contactEvidenced', followUpEvidenceRef: `CONTACT-${i}` },
      links: [{ targetRecordId: `SPLIT-${i}`, relation: 'priorAttempt' }, { targetRecordId: `CONTACT-${i}`, relation: 'contactEvidence' }] })) });
  const plan = good(assess(refresh(store, caller)));
  assert.equal(plan.route, 'review'); assert.equal(plan.communicationComplete, false);
  assert.deepEqual(plan.acceptedWithoutContact, ['CUS-01']); assert.deepEqual(plan.followUpTargets, []);
});

test('current-message history with another customers order cannot suppress a send', t => {
  const { store, caller, assess } = setup(t);
  store.saveChange({ incidentId: caller.incidentId, expectedRevision: 3, owner: 'B', operationId: 'wrong-customer-history', changeKind: 'test', records: [
    { recordId: 'RESULTS', kind: 'notificationResults', data: {} },
    { recordId: 'WRONG', kind: 'notificationAttempt', data: { customerId: 'CUS-03', orderIds: ['ORD-01'], operationId: 'WRONG-OP',
      concernKey: concernKey(caller.handover), status: 'accepted' }, links: [{ targetRecordId: 'RESULTS', relation: 'notificationResults' }] },
  ] });
  const result = assess(refresh(store, caller)); assert.equal(result.route, 'failed');
  if (result.route === 'failed') assert.equal(result.diagnosticCode, 'invalidAttemptOrders');
});

test('malformed history outcomes cannot be coerced into acceptance', t => {
  for (const status of [['accepted'], 1, null]) {
    const { store, caller, assess } = setup(t);
    store.saveChange({ incidentId: caller.incidentId, expectedRevision: 3, owner: 'B', operationId: 'bad-outcome', changeKind: 'test', records: [
      { recordId: 'RESULTS', kind: 'notificationResults', data: {} },
      { recordId: 'BAD', kind: 'notificationAttempt', data: { customerId: 'CUS-01', orderIds: ['ORD-01', 'ORD-02'], operationId: 'BAD-OP',
        concernKey: concernKey(caller.handover), status }, links: [{ targetRecordId: 'RESULTS', relation: 'notificationResults' }] },
    ] });
    const result = assess(refresh(store, caller)); assert.equal(result.route, 'failed');
    if (result.route === 'failed') assert.equal(result.diagnosticCode, 'invalidAttemptHistory');
  }
});

test('a changed investigation plans a new prepared message without removing earlier outcomes', t => {
  const { store, caller, assess } = setup(t);
  const withPrior = prior(store, caller, ['accepted', 'failed']);
  const before = good(assess(withPrior));
  store.saveChange({ incidentId: caller.incidentId, expectedRevision: 4, owner: 'A', operationId: 'new-investigation', changeKind: 'investigation',
    handover: { ...withPrior.handover, findings: 'A new fictional finding changes the message content.' }, records: [
      { recordId: 'NEW-INVESTIGATION', kind: 'investigation', data: { findings: 'A new fictional finding changes the message content.' } }] });
  const next = good(assess(refresh(store, caller)));
  assert.equal(next.route, 'prepare'); assert.notEqual(next.concernKey, before.concernKey);
  assert.equal(next.targets.length, 2); assert.equal(store.listRecords(caller.incidentId, 'notificationAttempt').length, 2);
});

test('non-fulfilled purchases, missing evidence, wrong listing and cleared findings use controlled recovery', t => {
  for (const variant of ['pending', 'missingEvidence', 'listing', 'noRisk']) {
    const { path, store, caller, assess } = setup(t);
    let value = caller;
    if (variant === 'pending' || variant === 'listing') {
      const db = openDatabase(path);
      try { db.exec(variant === 'pending' ? "UPDATE orders SET fulfilment_status = 'pending' WHERE order_id = 'ORD-01'"
        : "UPDATE products SET sale_status = 'available' WHERE product_id = 'PROD-01'"); } finally { db.close(); }
    } else {
      store.saveChange({ incidentId: caller.incidentId, expectedRevision: 3, owner: 'A', operationId: variant, changeKind: 'investigation', records: [],
        handover: { ...caller.handover, ...(variant === 'noRisk' ? { riskFinding: 'noRisk' as const } : { evidenceReferences: ['MISSING-EVIDENCE'] }) } });
      value = refresh(store, caller);
    }
    const plan = assess(value); assert.equal(plan.route, 'failed', variant);
  }
});

test('assessment rechecks the store after LoadIncident rather than trusting a stale worker result', t => {
  const { store, workers, caller } = setup(t);
  const loaded = workers.load(caller);
  store.saveChange({ incidentId: caller.incidentId, expectedRevision: 3, owner: 'B', operationId: 'intervening', changeKind: 'test', records: [] });
  const result = workers.assess({ ...caller, ...loaded }).bPlan;
  assert.equal(result.route, 'failed');
  if (result.route === 'failed') assert.equal(result.diagnosticCode, 'staleRevision');
});
