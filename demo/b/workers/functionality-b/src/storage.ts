import { existsSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';
import { canonicalJson, nonblank, parseHandoverInput, revision, type Handover, type HandoverInput, type JsonObject, type SaleStatus } from './case-data.js';

export const RECORD_OWNERS = {
  report: 'A', investigation: 'A', containment: 'A', lookup: 'A', evidence: 'A',
  notificationResults: 'B', notificationAttempt: 'B', followUp: 'B', reviewDecision: 'B', furtherWork: 'B',
} as const;
export type RecordKind = keyof typeof RECORD_OWNERS;
export interface NewRecord {
  recordId: string;
  kind: RecordKind;
  data: JsonObject;
  links?: { targetRecordId: string; relation: string }[];
}
export interface CaseChange {
  incidentId: string;
  expectedRevision: number;
  operationId: string;
  owner: 'A' | 'B';
  changeKind: string;
  records: NewRecord[];
  handover?: Handover;
  state?: 'open' | 'closed';
  productSaleStatus?: SaleStatus;
}
export interface SavedChange {
  savedRevision: number;
  currentRevision: number;
  recordIds: string[];
  replayed: boolean;
}
export interface StoredRecord {
  recordId: string; incidentId: string; revision: number; owner: 'A' | 'B'; kind: RecordKind; data: JsonObject;
}
export interface CaseSnapshot {
  incident: HandoverInput & { state: 'open' | 'closed' };
  records: StoredRecord[];
  links: { sourceRecordId: string; targetRecordId: string; relation: string }[];
  product: { productId: string; producerId: string; saleStatus: SaleStatus } | null;
  orders: { orderId: string; customerId: string; email: string | null; fulfilmentStatus: string | null }[];
  schemaVersion: number;
  journal: { operationId: string; state: string; request: JsonObject; result: JsonObject | null }[];
}
export class StaleRevisionError extends Error {}
export class OperationConflictError extends Error {}

export function openDatabase(path: string, readOnly = false): DatabaseSync {
  if (!existsSync(path)) throw new Error('Database is missing. Run db:init with an explicit profile first.');
  const db = new DatabaseSync(path, { readOnly, enableForeignKeyConstraints: true, timeout: 5000 });
  try {
    if (db.prepare('PRAGMA application_id').get()?.application_id !== 1112688206 ||
        ![1, 2].includes(Number(db.prepare('PRAGMA user_version').get()?.user_version))) {
      throw new Error('Expected BRFN schema version 1 or 2; refusing an unrelated or uninitialised file.');
    }
    return db;
  } catch (error) { db.close(); throw error; }
}

export class CaseStore {
  readonly #db: DatabaseSync;
  constructor(path: string, readOnly = false) { this.#db = openDatabase(path, readOnly); }
  close(): void { this.#db.close(); }

  // One read transaction prevents incident/history/catalog from representing
  // different committed revisions while another worker is saving.
  readCase(incidentId: string): CaseSnapshot | undefined {
    this.#db.exec('BEGIN');
    try {
      const snapshot = this.snapshot(incidentId);
      this.#db.exec('COMMIT');
      return snapshot;
    } catch (error) { if (this.#db.isTransaction) this.#db.exec('ROLLBACK'); throw error; }
  }

  private snapshot(incidentId: string): CaseSnapshot | undefined {
      const incident = this.getIncident(incidentId);
      let snapshot: CaseSnapshot | undefined;
      if (incident) {
        const schemaVersion = Number(this.#db.prepare('PRAGMA user_version').get()?.user_version);
        const row = incident.handover.productId === null ? undefined : this.#db.prepare(
          'SELECT product_id, producer_id, sale_status FROM products WHERE product_id = ?').get(incident.handover.productId);
        snapshot = { incident, records: this.listRecords(incidentId),
          links: this.#db.prepare('SELECT * FROM case_record_links WHERE incident_id = ? ORDER BY source_record_id, target_record_id, relation')
            .all(incidentId).map(r => ({ sourceRecordId: String(r.source_record_id), targetRecordId: String(r.target_record_id), relation: String(r.relation) })),
          product: row ? { productId: String(row.product_id), producerId: String(row.producer_id), saleStatus: row.sale_status as SaleStatus } : null,
          orders: incident.handover.productId === null ? [] : this.getProductOrders(incident.handover.productId), schemaVersion,
          journal: schemaVersion < 2 ? [] : this.#db.prepare('SELECT operation_id, state, request_json, result_json FROM notification_operations WHERE incident_id = ? ORDER BY operation_id')
            .all(incidentId).map(r => ({ operationId: String(r.operation_id), state: String(r.state), request: JSON.parse(String(r.request_json)) as JsonObject,
              result: r.result_json === null ? null : JSON.parse(String(r.result_json)) as JsonObject })) };
      }
      return snapshot;
  }

  getIncident(incidentId: string): (HandoverInput & { state: 'open' | 'closed' }) | undefined {
    const row = this.#db.prepare('SELECT * FROM incidents WHERE incident_id = ?').get(incidentId);
    if (!row) return undefined;
    return { ...parseHandoverInput({ incidentId: row.incident_id, incidentRevision: row.revision,
      handoverMode: row.handover_mode, handover: JSON.parse(String(row.handover_json)) }), state: row.state as 'open' | 'closed' };
  }

  listRecords(incidentId: string, kind?: RecordKind): StoredRecord[] {
    const rows = kind === undefined
      ? this.#db.prepare('SELECT * FROM case_records WHERE incident_id = ? ORDER BY revision, record_id').all(incidentId)
      : this.#db.prepare('SELECT * FROM case_records WHERE incident_id = ? AND kind = ? ORDER BY revision, record_id').all(incidentId, kind);
    return rows.map(row => ({ recordId: String(row.record_id), incidentId: String(row.incident_id),
      revision: Number(row.revision), owner: row.owner as 'A' | 'B', kind: row.kind as RecordKind,
      data: JSON.parse(String(row.data_json)) as JsonObject }));
  }

  changesSince(incidentId: string, afterRevision: number): { revision: number; operationId: string }[] {
    return this.#db.prepare('SELECT revision, operation_id FROM case_changes WHERE incident_id = ? AND revision > ? ORDER BY revision')
      .all(incidentId, afterRevision).map(r => ({ revision: Number(r.revision), operationId: String(r.operation_id) }));
  }

  getProductOrders(productId: string): { orderId: string; customerId: string; email: string | null; fulfilmentStatus: string | null }[] {
    return this.#db.prepare(`SELECT o.order_id, o.customer_id, c.email, o.fulfilment_status
      FROM order_items i JOIN orders o USING (order_id) JOIN customers c USING (customer_id)
      WHERE i.product_id = ? ORDER BY o.order_id`).all(productId).map(row => ({
        orderId: String(row.order_id), customerId: String(row.customer_id),
        email: row.email as string | null, fulfilmentStatus: row.fulfilment_status as string | null,
      }));
  }

  saveChange(change: CaseChange, validate?: (current: CaseSnapshot) => void): SavedChange {
    nonblank(change.incidentId, 'incidentId'); nonblank(change.operationId, 'operationId');
    nonblank(change.changeKind, 'changeKind'); revision(change.expectedRevision);
    if (change.owner !== 'A' && change.owner !== 'B') throw new Error('Expected owner A or B.');
    if (!Array.isArray(change.records)) throw new Error('records must be an array.');
    if (change.state !== undefined && !['open', 'closed'].includes(change.state)) throw new Error('Invalid state.');
    for (const record of change.records) {
      nonblank(record.recordId, 'recordId');
      if (!Object.hasOwn(RECORD_OWNERS, record.kind) || RECORD_OWNERS[record.kind] !== change.owner) {
        throw new Error('The record kind belongs to the other functionality.');
      }
      if (!record.data || typeof record.data !== 'object' || Array.isArray(record.data)) throw new Error('Record data must be an object.');
      for (const link of record.links ?? []) {
        nonblank(link.targetRecordId, 'targetRecordId'); nonblank(link.relation, 'relation');
      }
    }
    const request = canonicalJson(change);
    this.#db.exec('BEGIN IMMEDIATE');
    try {
      const prior = this.#db.prepare('SELECT incident_id, revision, request_json FROM case_changes WHERE operation_id = ?').get(change.operationId);
      const incident = this.getIncident(change.incidentId);
      if (!incident) throw new Error('Incident not found.');
      if (prior) {
        if (prior.incident_id !== change.incidentId || prior.request_json !== request) {
          throw new OperationConflictError('Operation ID was already used for different data.');
        }
        this.#db.exec('COMMIT');
        return { savedRevision: Number(prior.revision), currentRevision: incident.incidentRevision,
          recordIds: change.records.map(r => r.recordId), replayed: true };
      }
      if (incident.incidentRevision !== change.expectedRevision) throw new StaleRevisionError('Expected revision does not match the saved case.');
      if (incident.incidentRevision === Number.MAX_SAFE_INTEGER) throw new Error('Revision limit reached.');
      // BEGIN IMMEDIATE also excludes technical-journal writers. Validation is
      // synchronous/read-only and observes this exact transaction, not a prior read.
      if (validate && validate(this.snapshot(change.incidentId)!) !== undefined) throw new Error('Case validation must be synchronous and return no value.');
      const handover = parseHandoverInput({ ...incident, handover: change.handover ?? incident.handover }).handover;
      if (change.owner === 'B') {
        // B may maintain communication references/actions, but A owns findings,
        // lookup evidence and containment. Do not silently rewrite A's snapshot.
        for (const key of ['productId', 'producerId', 'orderLookupStatus', 'orderLinks', 'riskFinding',
          'findings', 'evidenceReferences', 'saleStatus'] as const) {
          if (canonicalJson(handover[key]) !== canonicalJson(incident.handover[key])) throw new Error(`B cannot change ${key}.`);
        }
      }
      if (change.productSaleStatus !== undefined) {
        if (change.owner !== 'A' || !handover.productId || handover.saleStatus !== change.productSaleStatus ||
            !['available', 'suspended', 'unknown'].includes(change.productSaleStatus)) throw new Error('Invalid A-owned listing change.');
        const updated = this.#db.prepare('UPDATE products SET sale_status = ? WHERE product_id = ?').run(change.productSaleStatus, handover.productId);
        if (updated.changes !== 1) throw new Error('Listing product not found.');
      }
      if (handover.productId) {
        const product = this.#db.prepare('SELECT sale_status FROM products WHERE product_id = ?').get(handover.productId);
        if (product && product.sale_status !== handover.saleStatus) throw new Error('Snapshot saleStatus differs from the actual listing.');
      }
      const savedRevision = incident.incidentRevision + 1;
      const updated = this.#db.prepare(`UPDATE incidents SET revision = ?, handover_json = ?, state = ?
        WHERE incident_id = ? AND revision = ?`).run(savedRevision, canonicalJson(handover), change.state ?? incident.state, change.incidentId, change.expectedRevision);
      if (updated.changes !== 1) throw new StaleRevisionError('Concurrent case change.');
      this.#db.prepare('INSERT INTO case_changes VALUES (?, ?, ?, ?, ?, ?, ?)').run(change.incidentId, savedRevision,
        change.operationId, change.owner, change.changeKind, request, new Date().toISOString());
      for (const record of change.records) {
        this.#db.prepare('INSERT INTO case_records VALUES (?, ?, ?, ?, ?, ?)').run(record.recordId, change.incidentId,
          savedRevision, change.owner, record.kind, canonicalJson(record.data));
      }
      for (const record of change.records) {
        for (const link of record.links ?? []) this.#db.prepare('INSERT INTO case_record_links VALUES (?, ?, ?, ?)')
          .run(change.incidentId, record.recordId, link.targetRecordId, link.relation);
      }
      this.#db.exec('COMMIT');
      return { savedRevision, currentRevision: savedRevision, recordIds: change.records.map(r => r.recordId), replayed: false };
    } catch (error) {
      if (this.#db.isTransaction) this.#db.exec('ROLLBACK');
      throw error;
    }
  }
}
