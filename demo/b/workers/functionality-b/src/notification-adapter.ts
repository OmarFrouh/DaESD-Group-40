import type { DatabaseSync } from 'node:sqlite';
import { canonicalJson, nonblank, type JsonObject } from './case-data.js';
import { openDatabase } from './storage.js';
import { reference } from './communication-data.js';

export interface NotificationRequest {
  operationId: string; incidentId: string; customerId: string; orderIds: string[];
  intendedAttempt: number; channel: 'email'; destination: string;
  message: { version: string; purpose: string; subject: string; body: string };
}
export interface NotificationResult {
  operationId: string; outcome: 'accepted' | 'failed'; timestamp: string;
  providerReference: string | null; reason: string | null; simulated: true;
}
export type SimulationControl = 'accepted' | 'failed' | 'serviceUnavailable' | 'acceptanceUnknown' | 'interruptBeforeCommit' | 'interruptAfterCommit';
export class NotificationError extends Error {
  constructor(readonly code: 'validationError' | 'operationConflict' | 'serviceUnavailable' | 'acceptanceUnknown', message: string) { super(message); }
}
export function normalizeRequest(value: NotificationRequest): NotificationRequest {
  try {
    canonicalJson(value);
    for (const field of ['operationId', 'incidentId', 'customerId', 'destination'] as const) nonblank(value[field], field);
    if (!Array.isArray(value.orderIds) || !value.orderIds.length) throw new Error('Missing orders.');
    value.orderIds.forEach(id => nonblank(id, 'orderId'));
    if (new Set(value.orderIds).size !== value.orderIds.length || !Number.isSafeInteger(value.intendedAttempt) || value.intendedAttempt < 1 ||
        value.channel !== 'email' || !/^[^\s@]+@brfn\.example$/.test(value.destination)) throw new Error('Invalid local simulation request.');
    for (const field of ['version', 'purpose', 'subject', 'body'] as const) nonblank(value.message[field], field);
    return { ...value, orderIds: [...value.orderIds].sort(), message: { ...value.message } };
  } catch { throw new NotificationError('validationError', 'A complete request with a fictional brfn.example destination is required.'); }
}

// This adapter performs no network I/O. A simulated send IS its durable terminal
// row. Result and invocation commit together, separate from business case saves.
export class NotificationAdapter {
  readonly #db: DatabaseSync;
  constructor(path: string) {
    this.#db = openDatabase(path);
    if (this.#db.prepare('PRAGMA user_version').get()?.user_version !== 2) {
      this.#db.close(); throw new Error('Run db:migrate before using the notification simulator.');
    }
  }
  close(): void { this.#db.close(); }
  invoke(raw: NotificationRequest, control: SimulationControl = 'accepted'): NotificationResult {
    const request = normalizeRequest(raw); const encoded = canonicalJson(request); const now = new Date().toISOString();
    if (!['accepted', 'failed', 'serviceUnavailable', 'acceptanceUnknown', 'interruptBeforeCommit', 'interruptAfterCommit'].includes(control)) {
      throw new NotificationError('validationError', 'Unknown simulator control.');
    }
    this.#db.exec('BEGIN IMMEDIATE');
    let result: NotificationResult | undefined; let deferred: NotificationError | undefined;
    try {
      const row = this.#db.prepare('SELECT * FROM notification_operations WHERE operation_id = ?').get(request.operationId);
      if (row && (row.request_json !== encoded || row.incident_id !== request.incidentId)) throw new NotificationError('operationConflict', 'The operation identity already has different frozen content.');
      if (!row) this.#db.prepare('INSERT INTO notification_operations VALUES (?, ?, ?, ?, NULL, ?)')
        .run(request.operationId, request.incidentId, encoded, 'prepared', now);
      let outcome: string;
      if (row?.state === 'terminal') { result = JSON.parse(String(row.result_json)) as NotificationResult; outcome = 'replay'; }
      else if (row?.state === 'unknown' || control === 'acceptanceUnknown') {
        this.#db.prepare("UPDATE notification_operations SET state = 'unknown' WHERE operation_id = ?").run(request.operationId);
        outcome = 'acceptanceUnknown'; deferred = new NotificationError('acceptanceUnknown', 'The original operation needs explicit reconciliation; no fresh send is permitted.');
      } else if (control === 'serviceUnavailable') {
        outcome = 'serviceUnavailable'; deferred = new NotificationError('serviceUnavailable', 'The simulator is unavailable before acceptance.');
      } else {
        result = { operationId: request.operationId, outcome: control === 'failed' ? 'failed' : 'accepted', timestamp: now,
          providerReference: control === 'failed' ? null : reference('SIM', { operationId: request.operationId }),
          reason: control === 'failed' ? 'Controlled local contact failure.' : null, simulated: true };
        this.#db.prepare("UPDATE notification_operations SET state = 'terminal', result_json = ? WHERE operation_id = ?").run(canonicalJson(result), request.operationId);
        outcome = result.outcome;
      }
      this.#db.prepare('INSERT INTO notification_invocations(operation_id, timestamp, outcome) VALUES (?, ?, ?)').run(request.operationId, now, outcome);
      if (control === 'interruptBeforeCommit' && outcome !== 'replay') throw new NotificationError('serviceUnavailable', 'Controlled interruption before durable commit.');
      this.#db.exec('COMMIT');
      if (control === 'interruptAfterCommit' && outcome !== 'replay') deferred = new NotificationError('acceptanceUnknown', 'Controlled interruption after commit; retry the original identity to reconcile.');
    } catch (error) { if (this.#db.isTransaction) this.#db.exec('ROLLBACK'); throw error; }
    if (deferred) throw deferred;
    if (!result) throw new Error('Missing terminal simulator result.');
    return result;
  }
  unresolved(incidentId: string): string[] {
    return this.#db.prepare("SELECT operation_id FROM notification_operations WHERE incident_id = ? AND state = 'unknown'")
      .all(incidentId).map(r => String(r.operation_id));
  }
  reconcile(operationId: string, outcome: 'accepted' | 'failed', evidence: JsonObject): NotificationResult {
    // Explicit simulator-only resolution. This is technical evidence, never a
    // business authority grant or proof of real provider delivery/contact.
    nonblank(evidence.explanation, 'reconciliation explanation'); canonicalJson(evidence);
    if (!['accepted', 'failed'].includes(outcome)) throw new Error('Invalid resolution.');
    this.#db.exec('BEGIN IMMEDIATE');
    try {
      const row = this.#db.prepare('SELECT * FROM notification_operations WHERE operation_id = ?').get(operationId);
      if (!row || row.state !== 'unknown') throw new Error('Only an unknown simulated operation can be explicitly reconciled.');
      const result: NotificationResult = { operationId, outcome, timestamp: new Date().toISOString(),
        providerReference: outcome === 'accepted' ? reference('SIM', { operationId }) : null,
        reason: outcome === 'failed' ? 'Explicitly reconciled fictional failure.' : null, simulated: true };
      this.#db.prepare("UPDATE notification_operations SET state = 'terminal', result_json = ? WHERE operation_id = ?").run(canonicalJson(result), operationId);
      this.#db.prepare('INSERT INTO notification_invocations(operation_id, timestamp, outcome, details_json) VALUES (?, ?, ?, ?)')
        .run(operationId, result.timestamp, 'reconciled', canonicalJson(evidence));
      this.#db.exec('COMMIT'); return result;
    } catch (error) { if (this.#db.isTransaction) this.#db.exec('ROLLBACK'); throw error; }
  }
}
