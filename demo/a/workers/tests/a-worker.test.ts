import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import test, { type TestContext } from 'node:test';
import { AWorker, InvalidDecision, StaleRevision, encode, type Values } from '../functionality-a.js';
import { storeReply } from '../producer-reply.js';
import { Camunda, completeJob, type ActivatedJob, type JobClient } from '../camunda.js';
import { initialise } from '../a-database.js';

const report = {
  reportId: 'REPORT-01', reporterRole: 'administrator', concern: 'Fictional quality concern',
  productReference: 'PROD-01', supportingEvidence: 'Fictional inspection evidence',
};

function setup(t: TestContext, policy = 'pending') {
  const db = new DatabaseSync(':memory:');
  t.after(() => db.close());
  for (const path of ['database/schema.sql', 'database/seed.sql', 'database/migrations/002-notification-journal.sql',
    'database/a-schema.sql', 'database/a-seed.sql']) {
    db.exec(readFileSync(path, 'utf8'));
  }
  const worker = new AWorker(db, 'BRFN_FunctionalityB', policy);
  return { db, worker };
}

test('A traces the original three orders and skips unrelated purchases', t => {
  const { worker } = setup(t);
  const opened = worker.handle('brfn-incident-open', report, '1', 'a');
  const product = worker.handle('brfn-product-lookup', { ...report, ...opened }, '2', 'a');
  assert.equal(product.productId, 'PROD-01');
  const producer = worker.handle('brfn-producer-lookup', product, '3', 'a');
  assert.equal(producer.producerId, 'SUP-01');
  const orders = worker.handle('brfn-order-lookup', product, '4', 'a');
  assert.deepEqual(orders.orderLinks, ['ORD-01', 'ORD-02', 'ORD-03'].map(orderId => ({
    orderId, fulfilmentStatus: 'fulfilled',
  })));
});

test('legacy JSON job receipts replay and a stale or substituted job cannot write twice', t => {
  const { worker, db } = setup(t);
  const opened = worker.handle('brfn-incident-open', report, '1', 'a');
  db.prepare('UPDATE worker_receipts SET input_json = ? WHERE job_key = ?').run(JSON.stringify(report), '1');
  assert.deepEqual(worker.handle('brfn-incident-open', report, '1', 'a'), opened);
  assert.throws(() => worker.handle('brfn-incident-open', { ...report, concern: 'Different concern' }, '1', 'a'), InvalidDecision);
  assert.throws(() => worker.handle('brfn-incident-open', report, '1', 'different-owner'), InvalidDecision);
  const values = { ...opened, uncertainties: ['Producer reply pending'] };
  const saved = worker.handle('brfn-evidence-gaps-save', values, '2', 'a');
  assert.deepEqual(worker.handle('brfn-evidence-gaps-save', values, '2', 'a'), saved);
  assert.throws(() => worker.handle('brfn-evidence-gaps-save', values, '3', 'a'), StaleRevision);
  assert.equal(db.prepare('SELECT count(*) AS count FROM case_changes').get()?.count, 2);
});

test('a listing decision requires the authorised actor and the exact listing', t => {
  const { worker, db } = setup(t);
  const opened = worker.handle('brfn-incident-open', report, '1', 'a');
  const approval = { ...opened, riskFinding: 'confirmed', productId: 'PROD-01', approvedProductId: 'PROD-01',
    suspensionApproved: true, restrictionReason: 'Confirmed issue' };
  assert.throws(() => worker.handle('brfn-listing-suspend', { ...approval, approvedBy: 'customer' }, '2', 'a'), InvalidDecision);
  assert.throws(() => worker.handle('brfn-listing-suspend', { ...approval, approvedBy: 'demo', approvedProductId: 'OTHER' }, '3', 'a'), InvalidDecision);
  assert.equal(db.prepare("SELECT sale_status FROM products WHERE product_id = 'PROD-01'").get()?.sale_status, 'available');
  assert.equal(worker.handle('brfn-listing-suspend', { ...approval, approvedBy: 'demo' }, '4', 'a').saleStatus, 'suspended');
});

test('a failed restriction write rolls back the listing, case revision and job receipt', t => {
  const { worker, db } = setup(t);
  const opened = worker.handle('brfn-incident-open', report, '1', 'a');
  db.exec(`
    CREATE TRIGGER reject_containment BEFORE INSERT ON case_records
    WHEN NEW.kind = 'containment'
    BEGIN SELECT RAISE(ABORT, 'containment storage unavailable'); END;
  `);
  const approval = { ...opened, riskFinding: 'confirmed', productId: 'PROD-01', approvedProductId: 'PROD-01',
    suspensionApproved: true, restrictionReason: 'Confirmed issue', approvedBy: 'demo' };
  assert.throws(() => worker.handle('brfn-listing-suspend', approval, '2', 'a'), /containment storage unavailable/);
  assert.equal(db.prepare('SELECT revision FROM incidents').get()?.revision, opened.incidentRevision);
  assert.equal(db.prepare("SELECT sale_status FROM products WHERE product_id = 'PROD-01'").get()?.sale_status, 'available');
  assert.equal(db.prepare("SELECT 1 FROM worker_receipts WHERE job_key = '2'").get(), undefined);
});

test('a replayed fictional producer reply keeps the saved content', t => {
  const { worker, db } = setup(t);
  const opened = worker.handle('brfn-incident-open', report, '1', 'a');
  const request = worker.handle('brfn-evidence-request-save', {
    ...opened, productId: 'PROD-01', producerId: 'SUP-01', requestedQuestions: 'Which batch?',
  }, '2', 'a');
  const sent = worker.handle('brfn-producer-request-send', { ...opened, ...request }, '3', 'a');
  storeReply(db, request.requestId, 'RESP-P', 'Batch 12');
  storeReply(db, request.requestId, 'RESP-P', 'Batch 12');
  assert.throws(() => storeReply(db, request.requestId, 'RESP-P', 'Batch 13'), /different reply/);
  worker.handle('brfn-evidence-response-save', {
    ...opened, ...request, ...sent, responseId: 'RESP-P', producerEvidence: 'Batch 12',
  }, '4', 'a');
  assert.equal(db.prepare("SELECT count(*) AS count FROM case_records WHERE kind = 'evidence'").get()?.count, 1);
  assert.equal(db.prepare('SELECT details FROM producer_inbox').get()?.details, 'Batch 12');
});

test('A retains the existing pending and explicitly configured early review paths', t => {
  for (const policy of ['pending', 'reviewInA']) {
    const { worker, db } = setup(t, policy);
    const opened = worker.handle('brfn-incident-open', report, '1', 'a');
    const assessment = worker.handle('brfn-incident-save-assessment', { ...opened,
      riskFinding: 'noRisk', findings: 'Inspection cleared the concern', evidenceReferences: [],
      productId: 'PROD-01', producerId: 'SUP-01', orderLookupStatus: 'noMatches',
    }, '2', 'a');
    assert.equal(assessment.earlyNoRiskClosurePolicy, policy);
    assert.equal(db.prepare('SELECT state FROM incidents').get()?.state, 'open');
    if (policy === 'reviewInA') {
      assert.equal(assessment.earlyClosureEligible, true);
      const reviewed = worker.handle('brfn-incident-early-review-save', { ...opened, ...assessment,
        earlyReviewDecision: 'close', earlyReviewReason: 'Evidence clears the concern', reviewedBy: 'demo',
      }, '3', 'a');
      assert.equal(reviewed.earlyClosureStatus, 'closed');
    }
  }
});

function assessedIncident(worker: AWorker) {
  let values: Values = { ...report, ...worker.handle('brfn-incident-open', report, '1', 'a') };
  for (const job of ['product', 'producer', 'order']) {
    values = { ...values, ...worker.handle(`brfn-${job}-lookup`, values, job, 'a') };
  }
  values = { ...values, riskFinding: 'confirmed', findings: 'Confirmed issue', customerImpactPossible: true,
    evidenceReferences: [], suspensionApproved: true, approvedProductId: 'PROD-01', approvedBy: 'demo',
    restrictionReason: 'Confirmed issue' };
  values = { ...values, ...worker.handle('brfn-listing-suspend', values, 'suspend', 'a') };
  return { ...values, ...worker.handle('brfn-incident-save-assessment', values, 'assessment', 'a') };
}

test('confirming a case after escalation preserves the handover shape and order links', t => {
  const { worker, db } = setup(t);
  const result = assessedIncident(worker);
  assert.equal(result.handoverMode, 'communicationAndReview');
  assert.equal(result.handover.saleStatus, 'suspended');
  assert.deepEqual(result.handover.outstandingActions, ['customerCommunication', 'authorisedReview']);
  assert.equal(db.prepare('SELECT handover_json FROM incidents').get()?.handover_json, encode(result.handover));
  assert.deepEqual(db.prepare('PRAGMA foreign_key_check').all(), []);
});

function zeroRecipientReturn(t: TestContext, outstandingActions: string[]) {
  const { worker, db } = setup(t);
  db.exec("DELETE FROM order_items WHERE product_id = 'PROD-01'");
  const sent = assessedIncident(worker);
  const incident = sent.incidentId;
  const revision = sent.incidentRevision + 1;
  const snapshot = { ...sent.handover, outstandingActions };
  const review = {
    incidentId: incident, decision: 'closed', reason: 'No affected orders',
    reviewedRevision: sent.incidentRevision, savedRevision: revision,
    reviewerId: 'demo', reviewerAuthorised: true, requiredActionsComplete: true,
    operatorCompletion: {
      actorId: 'demo', incidentId: incident, incidentRevision: sent.incidentRevision, elementId: 'AuthorisedReview',
      auditLogKey: '1-2', processInstanceKey: '3', elementInstanceKey: '4', userTaskKey: '5',
    },
  };
  db.prepare("INSERT INTO case_changes VALUES (?, ?, 'B-1', 'B', 'saveAuthorisedReview', '{}', CURRENT_TIMESTAMP)")
    .run(incident, revision);
  db.prepare('UPDATE incidents SET revision = ?, handover_json = ? WHERE incident_id = ?')
    .run(revision, encode(snapshot), incident);
  const save = db.prepare("INSERT INTO case_records VALUES (?, ?, ?, 'B', ?, ?)");
  save.run('B-REVIEW', incident, revision, 'reviewDecision', encode(review));
  save.run('B-UNAUTHORISED', incident, revision, 'reviewDecision', encode({ ...review,
    reviewerId: 'viewer', operatorCompletion: { ...review.operatorCompletion, actorId: 'viewer' },
  }));
  save.run('B-ZERO', incident, revision, 'notificationResults', encode({ assessmentType: 'zeroRecipients', recipientCount: 0 }));
  const lookup = String(db.prepare("SELECT record_id FROM case_records WHERE kind = 'lookup'").get()?.record_id);
  db.prepare("INSERT INTO case_record_links VALUES (?, 'B-ZERO', ?, 'basedOnLookup')").run(incident, lookup);
  const bResult = { incidentId: incident, action: 'closed', authorisedReviewId: 'B-REVIEW' };
  const returned = { ...sent, returnedRevision: revision, bResult };
  const verify = (values: Values, key: string) => worker.handle('brfn-incident-verify-b-outcome', values, key, 'a');
  return { db, bResult, returned, revision, verify };
}

test('A checks the exact B revision, case and authorised reviewer before zero-recipient closure', t => {
  const { db, bResult, returned, revision, verify } = zeroRecipientReturn(t, []);
  assert.equal(verify({ ...returned, bResult: { ...bResult, authorisedReviewId: 'B-UNAUTHORISED' } }, 'unauthorised').closureVerified, false);
  assert.equal(verify({ ...returned, returnedRevision: revision - 1 }, 'stale').closureVerified, false);
  assert.equal(verify({ ...returned, bResult: { ...bResult, incidentId: 'OTHER' } }, 'cross-case').closureVerified, false);
  assert.equal(verify({ ...returned, bResult: { ...bResult, authorisedReviewId: 'UNKNOWN' } }, 'missing').closureVerified, false);
  assert.equal(db.prepare('SELECT state FROM incidents').get()?.state, 'open');
  assert.equal(verify(returned, 'valid').closureVerified, true);
  assert.equal(verify(returned, 'valid').closureVerified, true);
  assert.equal(db.prepare('SELECT state FROM incidents').get()?.state, 'closed');
});

test('A refuses to close while the saved case still contains outstanding work', t => {
  const { db, returned, verify } = zeroRecipientReturn(t, ['customerCommunication']);
  assert.equal(verify(returned, 'outstanding').closureVerified, false);
  assert.equal(db.prepare('SELECT state FROM incidents').get()?.state, 'open');
});

for (const variant of ['retained', 'unreviewed', 'wrong-order', 'unlinked', 'missing-evidence-link', 'retargeted', 'superseded']) {
  test(`A checks previous notice evidence after findings change (${variant})`, t => {
    const { worker, db } = setup(t);
    const assessed = assessedIncident(worker);
    const incident = assessed.incidentId;
    let revision = assessed.incidentRevision;
    const snapshot = { ...assessed.handover, findings: 'Updated batch findings', notificationResultsRef: 'RESULTS' };
    const concern = { productId: snapshot.productId, findings: snapshot.findings, riskFinding: snapshot.riskFinding,
      evidenceReferences: snapshot.evidenceReferences, uncertainties: snapshot.uncertainties };
    const concernKey = 'CONCERN-' + createHash('sha256').update(encode(concern)).digest('hex');
    const saveRecord = db.prepare("INSERT INTO case_records VALUES (?, ?, ?, 'B', ?, ?)");
    const saveLink = db.prepare('INSERT INTO case_record_links VALUES (?, ?, ?, ?)');
    function save(...records: [string, string, Values][]) {
      revision += 1;
      db.prepare("INSERT INTO case_changes VALUES (?, ?, ?, 'B', 'testBChange', '{}', CURRENT_TIMESTAMP)")
        .run(incident, revision, `B-${revision}`);
      db.prepare('UPDATE incidents SET revision = ? WHERE incident_id = ?').run(revision, incident);
      for (const [ref, kind, data] of records) saveRecord.run(ref, incident, revision, kind, encode(data));
    }
    save(['ORIGINAL', 'notificationAttempt', { customerId: 'CUS-01',
      orderIds: variant === 'wrong-order' ? ['ORD-01'] : ['ORD-01', 'ORD-02'],
      status: 'accepted', concernKey: 'old-findings' }]);
    save(['SCOPE', 'reviewDecision', { incidentId: incident, decision: 'both', reason: 'Recheck and contact selected customers',
      reviewedRevision: revision, savedRevision: revision + 1, reviewerId: 'demo', reviewerAuthorised: true,
      reviewedEvidenceReferences: variant === 'unreviewed' ? [] : ['ORIGINAL'],
      operatorCompletion: { actorId: 'demo', incidentId: incident, incidentRevision: revision, elementId: 'AuthorisedReview',
        auditLogKey: '1-2', processInstanceKey: '3', elementInstanceKey: '4', userTaskKey: '5' },
    }], ['WORK', 'furtherWork', { incidentId: incident, action: 'both', sourceReviewId: 'SCOPE',
      savedRevision: revision + 1, reviewerAuthorised: true,
      communicationTargetIds: variant === 'retargeted' ? ['CUS-01', 'CUS-02'] : ['CUS-02'],
    }]);
    if (variant !== 'unlinked') {
      saveLink.run(incident, 'WORK', 'SCOPE', 'authorisedBy');
      saveLink.run(incident, 'SCOPE', 'WORK', 'requestsWork');
    }
    if (variant !== 'missing-evidence-link') saveLink.run(incident, 'SCOPE', 'ORIGINAL', 'reviewEvidence');
    if (variant === 'superseded') {
      save(['LATER', 'furtherWork', { action: 'investigate', carriedForwardWorkRefs: ['WORK'] }]);
      saveLink.run(incident, 'LATER', 'WORK', 'supersedesWork');
    }
    save(['REPEAT', 'notificationAttempt', { customerId: 'CUS-02', orderIds: ['ORD-03'], status: 'accepted', concernKey }],
      ['RESULTS', 'notificationResults', { stage: 'sendComplete', workRequestRef: 'WORK' }]);
    assert.equal(worker.communicationRecorded({ incident_id: incident }, snapshot), variant === 'retained');
  });
}

test('Camunda task completion supplies the authenticated actor for A', async t => {
  const { worker, db } = setup(t);
  const opened = worker.handle('brfn-incident-open', report, '1', 'a');
  const submitted: { route: string; body: unknown }[] = [];
  const client: JobClient = {
    async request(route, body) { submitted.push({ route, body }); },
    async task() { return { processInstanceKey: 'a', elementInstanceKey: 'e', userTaskKey: 't', completionDate: '2026-11-22' }; },
    async completionActor() { return 'demo'; },
  };
  const job: ActivatedJob = { type: 'brfn-listing-suspend', jobKey: '2', processDefinitionKey: 'version',
    processInstanceKey: 'a', retries: 1, variables: { ...opened, riskFinding: 'confirmed', productId: 'PROD-01',
      approvedProductId: 'PROD-01', suspensionApproved: true, restrictionReason: 'Confirmed issue', approvedBy: 'forged' } };
  await completeJob(client, worker, job);
  assert.equal(submitted[0]?.route, '/jobs/2/completion');
  const row = db.prepare("SELECT data_json FROM case_records WHERE kind = 'containment'").get();
  assert.equal(JSON.parse(String(row?.data_json)).approvedBy, 'demo');
});

test('the audit lookup ignores the task assignee and rejects ambiguous completion evidence', async t => {
  const client = new Camunda('http://127.0.0.1:8080/v2', { CAMUNDA_AUTH_STRATEGY: 'BASIC' });
  const task = { processInstanceKey: '3', elementInstanceKey: '2', userTaskKey: '1', completionDate: '2026-11-22', assignee: 'demo' };
  const audit = {
    processInstanceKey: '3', elementInstanceKey: '2', userTaskKey: '1', entityType: 'USER_TASK',
    operationType: 'COMPLETE', result: 'SUCCESS', category: 'USER_TASKS', actorType: 'USER', actorId: 'viewer',
  };
  const response = { items: [audit], page: { hasMoreTotalItems: false } };
  t.mock.method(client, 'request', async () => response);
  assert.equal(await client.completionActor(task), 'viewer');
  response.items.push(audit);
  assert.equal(await client.completionActor(task), undefined);
});

test('A setup leaves an incompatible SQLite file intact', t => {
  const folder = mkdtempSync(join(tmpdir(), 'brfn-legacy-'));
  t.after(() => rmSync(folder, { recursive: true }));
  const file = join(folder, 'old.sqlite');
  const db = new DatabaseSync(file);
  db.exec('CREATE TABLE previous_case (id TEXT PRIMARY KEY)');
  db.close();
  const original = readFileSync(file);
  assert.throws(() => initialise(file), /BRFN SQLite v2/);
  assert.deepEqual(readFileSync(file), original);
});
