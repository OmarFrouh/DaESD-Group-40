import { closeSync, mkdirSync, openSync, readFileSync, unlinkSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import { PROJECT_ROOT } from './config.js';
import { canonicalJson, parseHandoverInput, type JsonObject } from './case-data.js';
import { RECORD_OWNERS, type NewRecord } from './storage.js';
import { concernKey } from './communication-data.js';
import { migrateDatabase } from './database-migrations.js';

const dataDir = resolve(PROJECT_ROOT, 'examples/functionality-b/demo-data');
interface Profile {
  profileId: string; inputFile: string;
  orderProductOverrides: { orderId: string; productIds: string[] }[];
  requiredPriorNotificationResultsRef: string | null;
}
const profiles = (JSON.parse(readFileSync(resolve(dataDir, 'scenario-profiles.json'), 'utf8')) as { profiles: Profile[] }).profiles;
export const PROFILE_IDS = ['catalog', ...profiles.map(p => p.profileId)];

export function createDemoDatabase(path: string, profileId: string): void {
  if (!PROFILE_IDS.includes(profileId)) throw new Error(`Unknown profile. Choose ${PROFILE_IDS.join(', ')}.`);
  mkdirSync(dirname(path), { recursive: true });
  // Exclusive creation: there is deliberately no overwrite/reset switch.
  closeSync(openSync(path, 'wx'));
  let db: DatabaseSync | undefined;
  try {
    db = new DatabaseSync(path, { enableForeignKeyConstraints: true, timeout: 5000 });
    db.exec('BEGIN IMMEDIATE');
    db.exec(readFileSync(resolve(PROJECT_ROOT, 'database/schema.sql'), 'utf8'));
    db.exec(readFileSync(resolve(PROJECT_ROOT, 'database/seed.sql'), 'utf8'));
    db.prepare('INSERT INTO demo_metadata VALUES (?, ?)').run('profileId', profileId);
    const profile = profiles.find(p => p.profileId === profileId);
    if (profile) {
      const input = parseHandoverInput(JSON.parse(readFileSync(resolve(dataDir, profile.inputFile), 'utf8')));
      const h = input.handover;
      for (const override of profile.orderProductOverrides) {
        db.prepare('DELETE FROM order_items WHERE order_id = ?').run(override.orderId);
        for (const productId of override.productIds) db.prepare('INSERT INTO order_items VALUES (?, ?)').run(override.orderId, productId);
      }
      db.prepare('UPDATE products SET sale_status = ? WHERE product_id = ?').run(h.saleStatus, h.productId);
      db.prepare('INSERT INTO incidents VALUES (?, ?, ?, ?, ?)').run(input.incidentId, input.incidentRevision,
        'open', input.handoverMode, canonicalJson(h));
      // One explicitly fictional baseline snapshot, not invented revisions 1-2.
      db.prepare('INSERT INTO case_changes VALUES (?, ?, ?, ?, ?, ?, ?)').run(input.incidentId, input.incidentRevision,
        `seed:${profileId}`, 'seed', 'fictionalBaseline', canonicalJson({ profileId, input }), '2026-01-01T12:00:00.000Z');
      const fictional = (data: JsonObject): JsonObject => ({ ...data, fictionalSeed: true });
      const records: NewRecord[] = [
        { recordId: `REPORT-${input.incidentId}`, kind: 'report', data: fictional({ productId: h.productId, description: 'Fictional report for standalone component testing.' }) },
        { recordId: `INVESTIGATION-${input.incidentId}`, kind: 'investigation', data: fictional({ riskFinding: h.riskFinding, findings: h.findings, uncertainties: h.uncertainties }) },
        ...h.evidenceReferences.map(recordId => ({ recordId, kind: 'evidence' as const, data: fictional({ riskFinding: h.riskFinding, findings: h.findings, uncertainties: h.uncertainties }) })),
      ];
      if (h.orderLookupStatus !== 'notRun') records.push({ recordId: `LOOKUP-${input.incidentId}`, kind: 'lookup',
        data: fictional({ productId: h.productId, status: h.orderLookupStatus, orderLinks: h.orderLinks }) });
      if (h.saleStatus === 'suspended') records.push({ recordId: `CONTAINMENT-${input.incidentId}`, kind: 'containment',
        data: fictional({ productId: h.productId, action: 'suspended', reason: h.findings }) });
      if (profile.requiredPriorNotificationResultsRef) {
        const resultsRef = profile.requiredPriorNotificationResultsRef;
        records.push({ recordId: resultsRef, kind: 'notificationResults', data: fictional({
          productId: h.productId, concernKey: concernKey(h), scope: 'inputAndHistoryLoadingOnly',
          description: 'Fictional provider acceptance only. Contact-completion policy is unresolved; not closure evidence.' }) });
        for (const customerId of ['CUS-01', 'CUS-02']) {
          const attemptId = `ATTEMPT-${input.incidentId}-${customerId}`;
          const orderIds = customerId === 'CUS-01' ? ['ORD-01', 'ORD-02'] : ['ORD-03'];
          records.push({ recordId: attemptId, kind: 'notificationAttempt', data: fictional({ customerId, orderIds,
            operationId: `seed:${input.incidentId}:initial:v1:${customerId}`, purpose: 'incidentConcern', messageVersion: 1,
            concernKey: concernKey(h), intendedAttempt: 1,
            attemptedAt: '2026-01-01T11:00:00.000Z', channel: 'email', status: 'accepted',
            providerReference: `FICTIONAL-${attemptId}` }),
            links: [{ targetRecordId: resultsRef, relation: 'notificationResults' }] });
        }
      }
      for (const r of records) db.prepare('INSERT INTO case_records VALUES (?, ?, ?, ?, ?, ?)').run(r.recordId,
        input.incidentId, input.incidentRevision, RECORD_OWNERS[r.kind], r.kind, canonicalJson(r.data));
      for (const r of records) for (const link of r.links ?? []) db.prepare('INSERT INTO case_record_links VALUES (?, ?, ?, ?)')
        .run(input.incidentId, r.recordId, link.targetRecordId, link.relation);
    }
    if (db.prepare('PRAGMA foreign_key_check').all().length) throw new Error('Seed foreign key check failed.');
    if (db.prepare('PRAGMA integrity_check').get()?.integrity_check !== 'ok') throw new Error('Seed integrity check failed.');
    db.exec('COMMIT');
    migrateDatabase(db);
    db.close();
  } catch (error) {
    if (db?.isOpen) db.close();
    // Only the exact file this invocation exclusively created is removed on failure.
    unlinkSync(path);
    throw error;
  }
}
