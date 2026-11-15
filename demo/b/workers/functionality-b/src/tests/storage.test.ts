import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';
import { spawnSync } from 'node:child_process';
import { test } from 'node:test';
import { canonicalJson, parseHandoverInput } from '../case-data.js';
import { PROJECT_ROOT } from '../config.js';
import { createDemoDatabase, PROFILE_IDS } from '../seed-database.js';
import { CaseStore, openDatabase, OperationConflictError, StaleRevisionError, type CaseChange } from '../storage.js';

function fixture(t: { after(fn: () => void): void }, profile = 'confirmed') {
  const dir = mkdtempSync(resolve(tmpdir(), 'brfn-storage-'));
  const path = resolve(dir, 'brfn-demo.sqlite');
  createDemoDatabase(path, profile);
  const store = new CaseStore(path);
  // Windows retains open SQLite files. Close BEFORE deleting only this unique
  // temporary directory; never delete BRFN_DB_PATH or an existing user folder.
  t.after(() => { store.close(); rmSync(dir, { recursive: true }); });
  return { path, store };
}
function change(overrides: Partial<CaseChange> = {}): CaseChange {
  return { incidentId: 'INC-DEMO-01', expectedRevision: 3, operationId: 'B:save:1', owner: 'B', changeKind: 'recordCommunication',
    records: [{ recordId: 'NOTIFY-NEW', kind: 'notificationResults', data: { status: 'pending' } }], ...overrides };
}

test('all six standalone profiles reproduce their input, listing and purchase distinctions', t => {
  for (const profile of PROFILE_IDS.filter(p => p !== 'catalog')) {
    const { path, store } = fixture(t, profile);
    const input = parseHandoverInput(JSON.parse(readFileSync(resolve(PROJECT_ROOT, `examples/functionality-b/handover-inputs/${profile}.json`), 'utf8')));
    assert.deepEqual(store.getIncident(input.incidentId), { ...input, state: 'open' });
    const db = openDatabase(path, true);
    try {
      assert.equal(db.prepare('PRAGMA integrity_check').get()?.integrity_check, 'ok');
      assert.deepEqual(db.prepare('PRAGMA foreign_key_check').all(), []);
      assert.equal(db.prepare('SELECT sale_status FROM products WHERE product_id = ?').get('PROD-01')?.sale_status, input.handover.saleStatus);
      assert.equal(db.prepare('SELECT count(*) AS n FROM case_changes').get()?.n, 1, 'revision 3 is one seed snapshot, not invented earlier saves');
    } finally { db.close(); }
    const orders = store.getProductOrders('PROD-01');
    assert.deepEqual(orders.map(o => o.orderId), profile === 'no-matches' ? [] : ['ORD-01', 'ORD-02', 'ORD-03']);
    assert.ok(orders.every(o => o.customerId !== 'CUS-03'));
    const lookups = store.listRecords(input.incidentId, 'lookup');
    assert.equal(lookups.length, profile === 'lookup-not-run' ? 0 : 1);
    if (lookups.length) assert.equal(lookups[0]?.data.status, input.handover.orderLookupStatus);
    for (const ref of input.handover.evidenceReferences) assert.ok(store.listRecords(input.incidentId).some(r => r.recordId === ref));
    assert.equal(store.listRecords(input.incidentId, 'reviewDecision').length, 0);
    assert.equal(store.listRecords(input.incidentId, 'notificationAttempt').length, profile === 'review-only' ? 2 : 0);
  }
});

test('SQL fictional catalog matches the supplied JSON catalog exactly', t => {
  const { path, store } = fixture(t, 'catalog');
  const catalog = JSON.parse(readFileSync(resolve(PROJECT_ROOT, 'examples/functionality-b/demo-data/catalog.json'), 'utf8'));
  const db = openDatabase(path, true);
  try {
    assert.deepEqual(db.prepare('SELECT producer_id AS producerId, name FROM producers ORDER BY producer_id').all().map(r => ({ ...r })), catalog.producers);
    assert.deepEqual(db.prepare('SELECT product_id AS productId, producer_id AS producerId, name FROM products ORDER BY product_id').all().map(r => ({ ...r })), catalog.products);
    assert.deepEqual(db.prepare('SELECT customer_id AS customerId, name, email FROM customers ORDER BY customer_id').all().map(r => ({ ...r })), catalog.customers);
    const orders = db.prepare('SELECT order_id AS orderId, customer_id AS customerId, fulfilment_status AS fulfilmentStatus FROM orders ORDER BY order_id').all()
      .map(r => ({ ...r, productIds: db.prepare('SELECT product_id FROM order_items WHERE order_id = ? ORDER BY product_id').all(String(r.orderId)).map(i => i.product_id) }));
    assert.deepEqual(orders, catalog.orders);
    assert.equal(db.prepare('SELECT count(*) AS n FROM incidents').get()?.n, 0);
    assert.equal(store.getIncident('INC-DEMO-01'), undefined);
  } finally { db.close(); }
});

test('initialisation refuses existing files and invalid profiles without changing data', t => {
  const { path, store } = fixture(t);
  const before = readFileSync(path);
  assert.throws(() => createDemoDatabase(path, 'no-matches'), /EEXIST/);
  assert.throws(() => createDemoDatabase(path, 'typo'), /Unknown profile/);
  assert.deepEqual(readFileSync(path), before);
  assert.equal(store.getIncident('INC-DEMO-01')?.incidentRevision, 3);
});

test('workers refuse missing or unrelated files instead of creating a new store', t => {
  const { path } = fixture(t);
  const missing = resolve(path, '..', 'missing.sqlite');
  assert.throws(() => new CaseStore(missing), /Database is missing/);
  assert.equal(existsSync(missing), false);
  const unrelated = resolve(PROJECT_ROOT, 'package.json');
  assert.throws(() => new CaseStore(unrelated));
});

test('database inspection returns failure for broken foreign keys and success for a healthy file', t => {
  const { path } = fixture(t);
  const inspect = () => spawnSync(process.execPath, [resolve(PROJECT_ROOT, 'dist/database-cli.js'), 'inspect', '--path', path],
    { encoding: 'utf8', timeout: 10_000 });
  assert.equal(inspect().status, 0);
  const db = openDatabase(path);
  try {
    db.exec('PRAGMA foreign_keys = OFF');
    db.prepare('INSERT INTO orders VALUES (?, ?, ?)').run('BROKEN-ORDER', 'MISSING-CUSTOMER', 'fulfilled');
  } finally { db.close(); }
  const result = inspect();
  assert.ok(result.stdout.includes('foreignKeyErrors'), result.stderr);
  assert.notEqual(result.status, 0, 'a failing foreign-key check must produce a nonzero exit status');
});

test('handover string arrays reject sparse arrays rather than returning undefined entries', () => {
  const input = JSON.parse(readFileSync(resolve(PROJECT_ROOT, 'examples/functionality-b/handover-inputs/confirmed.json'), 'utf8'));
  for (const key of ['evidenceReferences', 'uncertainties', 'outstandingActions']) {
    assert.throws(() => parseHandoverInput({ ...input, handover: { ...input.handover, [key]: new Array(1) } }));
  }
});

test('case revision, immutable records and operation identity commit together and survive reopening', t => {
  const { path, store } = fixture(t);
  const result = store.saveChange(change());
  assert.deepEqual(result, { savedRevision: 4, currentRevision: 4, recordIds: ['NOTIFY-NEW'], replayed: false });
  const reopened = new CaseStore(path, true);
  try {
    assert.equal(reopened.getIncident('INC-DEMO-01')?.incidentRevision, 4);
    assert.equal(reopened.listRecords('INC-DEMO-01', 'notificationResults')[0]?.revision, 4);
    assert.deepEqual(reopened.listRecords('INC-DEMO-01', 'notificationResults')[0]?.data, { status: 'pending' });
  } finally { reopened.close(); }
  const db = openDatabase(path);
  try {
    assert.throws(() => db.prepare("UPDATE case_records SET data_json = '{}' WHERE record_id = ?").run('NOTIFY-NEW'), /append-only/);
    assert.throws(() => db.prepare('DELETE FROM case_changes WHERE revision = 4').run(), /append-only/);
    assert.throws(() => db.prepare('UPDATE incidents SET revision = revision + 2').run(), /exactly once/);
  } finally { db.close(); }
});

test('two independent connections reject the losing stale writer', t => {
  const { path, store } = fixture(t);
  const other = new CaseStore(path);
  try {
    assert.equal(other.getIncident('INC-DEMO-01')?.incidentRevision, 3);
    store.saveChange(change());
    assert.throws(() => other.saveChange(change({ operationId: 'losing-writer', records: [
      { recordId: 'MUST-NOT-EXIST', kind: 'followUp', data: {} }] })), StaleRevisionError);
    assert.equal(other.getIncident('INC-DEMO-01')?.incidentRevision, 4);
    assert.equal(other.listRecords('INC-DEMO-01', 'followUp').length, 0);
  } finally { other.close(); }
});

test('a constraint failure rolls back the revision, every record and the reserved operation ID', t => {
  const { store } = fixture(t);
  const bad = change({ records: [
    { recordId: 'DUPLICATE', kind: 'notificationAttempt', data: { status: 'accepted' } },
    { recordId: 'DUPLICATE', kind: 'notificationAttempt', data: { status: 'failed' } },
  ] });
  assert.throws(() => store.saveChange(bad), /UNIQUE constraint/);
  assert.equal(store.getIncident('INC-DEMO-01')?.incidentRevision, 3);
  assert.equal(store.listRecords('INC-DEMO-01', 'notificationAttempt').length, 0);
  assert.equal(store.saveChange(change()).savedRevision, 4, 'failed operation ID was rolled back too');
});

test('retry returns the original saved revision plus the current revision without duplicating history', t => {
  const { store } = fixture(t);
  store.saveChange(change());
  store.saveChange(change({ operationId: 'next-operation', expectedRevision: 4, records: [] }));
  assert.deepEqual(store.saveChange(change()), { savedRevision: 4, currentRevision: 5, recordIds: ['NOTIFY-NEW'], replayed: true });
  assert.equal(store.listRecords('INC-DEMO-01', 'notificationResults').length, 1);
  assert.throws(() => store.saveChange(change({ changeKind: 'different' })), OperationConflictError);
  assert.equal(store.getIncident('INC-DEMO-01')?.incidentRevision, 5);
});

test('record links reject a target belonging to another incident and roll the whole save back', t => {
  const { path, store } = fixture(t);
  const db = openDatabase(path);
  try {
    const input = store.getIncident('INC-DEMO-01')!;
    db.exec('BEGIN IMMEDIATE');
    db.prepare('INSERT INTO incidents VALUES (?, ?, ?, ?, ?)').run('OTHER', 1, 'open', input.handoverMode, canonicalJson(input.handover));
    db.prepare('INSERT INTO case_changes VALUES (?, ?, ?, ?, ?, ?, ?)').run('OTHER', 1, 'other:baseline', 'seed', 'fictionalBaseline', '{}', '2026-01-01T12:00:00.000Z');
    db.prepare('INSERT INTO case_records VALUES (?, ?, ?, ?, ?, ?)').run('OTHER-REVIEW', 'OTHER', 1, 'B', 'reviewDecision', '{}');
    db.exec('COMMIT');
  } finally { db.close(); }
  assert.throws(() => store.saveChange(change({ records: [{ recordId: 'NEW-REVIEW', kind: 'reviewDecision', data: {},
    links: [{ targetRecordId: 'OTHER-REVIEW', relation: 'previousReview' }] }] })), /FOREIGN KEY/);
  assert.equal(store.getIncident('INC-DEMO-01')?.incidentRevision, 3);
  assert.equal(store.listRecords('INC-DEMO-01', 'reviewDecision').length, 0);
});

test('ownership and actual listing changes are enforced together with rollback', t => {
  const { path, store } = fixture(t);
  const input = store.getIncident('INC-DEMO-01')!;
  assert.throws(() => store.saveChange(change({ records: [{ recordId: 'BAD', kind: 'investigation', data: {} }] })), /other functionality/);
  assert.throws(() => store.saveChange(change({ handover: { ...input.handover, riskFinding: 'noRisk' } })), /B cannot change/);
  assert.throws(() => store.saveChange(change({ owner: 'A', records: [], handover: { ...input.handover, saleStatus: 'available' } })), /actual listing/);
  const listingChange = change({ owner: 'A', productSaleStatus: 'available', handover: { ...input.handover, saleStatus: 'available' },
    records: [{ recordId: 'SAME', kind: 'containment', data: {} }, { recordId: 'SAME', kind: 'containment', data: {} }] });
  assert.throws(() => store.saveChange(listingChange), /UNIQUE/);
  const db = openDatabase(path, true);
  try { assert.equal(db.prepare('SELECT sale_status FROM products WHERE product_id = ?').get('PROD-01')?.sale_status, 'suspended'); }
  finally { db.close(); }
  assert.equal(store.saveChange({ ...listingChange, records: [listingChange.records[0]!] }).savedRevision, 4);
  assert.equal(store.getIncident('INC-DEMO-01')?.handover.saleStatus, 'available');
});

test('review-only seed supports history loading without assuming acceptance proves contact or authorises closure', t => {
  const { store } = fixture(t, 'review-only');
  const incident = 'INC-DEMO-02';
  assert.ok(store.listRecords(incident, 'notificationResults').some(r => r.recordId === 'NOTIFY-DEMO-02'));
  assert.deepEqual(store.listRecords(incident, 'notificationAttempt').map(r => r.data.status), ['accepted', 'accepted']);
  const attempts = store.listRecords(incident, 'notificationAttempt');
  assert.ok(attempts.every(r => r.data.fictionalSeed === true && typeof r.data.operationId === 'string' && r.data.messageVersion === 1));
  assert.equal(store.listRecords(incident, 'followUp').length, 0);
  assert.equal(store.listRecords(incident, 'notificationResults')[0]?.data.scope, 'inputAndHistoryLoadingOnly');
  assert.equal(store.listRecords(incident, 'reviewDecision').length, 0);
  assert.equal(store.getIncident(incident)?.state, 'open');
});

test('bounded sequence model: successes increment once; retries, stale writes and failed transactions never increment', t => {
  // Exhaustively cover all 4^3 command sequences, without another test dependency.
  for (let sequence = 0; sequence < 64; sequence++) {
    const { store } = fixture(t);
    let expected = 3;
    let successful: CaseChange | undefined;
    let n = sequence;
    for (let step = 0; step < 3; step++, n = Math.floor(n / 4)) {
      const command = n % 4;
      const request = change({ operationId: `op:${step}`, expectedRevision: expected, records: [
        { recordId: `record:${step}`, kind: 'followUp', data: { step } }] });
      if (command === 0) { store.saveChange(request); expected++; successful = request; }
      else if (command === 1 && successful) assert.equal(store.saveChange(successful).replayed, true);
      else if (command === 2) assert.throws(() => store.saveChange({ ...request, expectedRevision: expected + 1 }), StaleRevisionError);
      else {
        const record = request.records[0]!;
        assert.throws(() => store.saveChange({ ...request, records: [record, record] }), /UNIQUE/);
      }
      assert.equal(store.getIncident('INC-DEMO-01')?.incidentRevision, expected, `sequence ${sequence}, step ${step}`);
      assert.equal(store.listRecords('INC-DEMO-01', 'followUp').length, expected - 3);
    }
  }
});

test('canonical JSON roundtrips finite JSON and ignores object insertion order while preserving array order', () => {
  const values = [null, true, false, 0, -12.5, '', 'quotes"\\\n', [], {}, [1, null, 'a'], { z: [false, {}], a: null }];
  for (const value of values) {
    assert.deepEqual(JSON.parse(canonicalJson(value)), value);
    assert.equal(canonicalJson({ b: value, a: 1 }), canonicalJson({ a: 1, b: value }));
    assert.equal(canonicalJson(JSON.parse(canonicalJson(value))), canonicalJson(value));
  }
  assert.notEqual(canonicalJson([1, 2]), canonicalJson([2, 1]));
  for (const value of [undefined, NaN, Infinity, 1n, new Date(), { a: undefined }, new Array(1)]) {
    assert.throws(() => canonicalJson(value));
  }
});

test('handover shape retains unknown/null values and distinct lookup states; rejects unsafe revisions and missing arrays', () => {
  const input = JSON.parse(readFileSync(resolve(PROJECT_ROOT, 'examples/functionality-b/handover-inputs/confirmed.json'), 'utf8'));
  for (const orderLookupStatus of ['matched', 'noMatches', 'failed', 'notRun']) {
    const parsed = parseHandoverInput({ ...input, handover: { ...input.handover, productId: null, producerId: null,
      orderLookupStatus, saleStatus: 'unknown', orderLinks: [{ orderId: 'unknown-order', fulfilmentStatus: null }] } });
    assert.equal(parsed.handover.orderLookupStatus, orderLookupStatus);
    assert.equal(parsed.handover.productId, null);
    assert.equal(parsed.handover.orderLinks[0]?.fulfilmentStatus, null);
  }
  for (const incidentRevision of [0, -1, 1.5, '3', Number.MAX_SAFE_INTEGER + 1]) assert.throws(() => parseHandoverInput({ ...input, incidentRevision }));
  assert.throws(() => parseHandoverInput({ ...input, handover: { ...input.handover, uncertainties: null } }));
});
