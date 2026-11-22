import { randomUUID } from 'node:crypto';
import type { DatabaseSync } from 'node:sqlite';
import { databasePath, openDatabase } from './a-database.js';
import { Camunda } from './camunda.js';

export function storeReply(db: DatabaseSync, requestId: string, responseId: string, details: string): void {
  db.exec('BEGIN IMMEDIATE');
  try {
    db.prepare(`
      INSERT INTO producer_inbox (response_id, request_id, details)
      VALUES (?, ?, ?) ON CONFLICT (response_id) DO NOTHING
    `).run(responseId, requestId, details);
    const saved = db.prepare('SELECT request_id, details FROM producer_inbox WHERE response_id = ?').get(responseId);
    if (saved?.request_id !== requestId || saved.details !== details) {
      throw new Error('Response reference already belongs to a different reply');
    }
    db.exec('COMMIT');
  } catch (error) {
    if (db.isTransaction) db.exec('ROLLBACK');
    throw error;
  }
}

export async function publishReply(reportId: string, options: { responseId?: string; requestId?: string; url?: string }) {
  const responseId = options.responseId ?? `EVIDENCE-DEMO-${randomUUID().replaceAll('-', '')}`;
  const requestId = options.requestId ?? null;
  const details = 'Fictional quality inspection confirmed a packaging seal defect on the affected batch.';
  const db = openDatabase(databasePath());
  let correlationKey: string;
  try {
    const requests = db.prepare(`
      SELECT e.request_id, e.correlation_key
      FROM evidence_requests e JOIN a_incident_processes r USING (incident_id)
      WHERE r.report_id = ? AND e.status IN ('sent', 'answered')
      AND (? IS NULL OR e.request_id = ?)
    `).all(reportId, requestId, requestId);
    const saved = requests.length === 1 ? requests[0] : undefined;
    if (typeof saved?.request_id !== 'string' || typeof saved.correlation_key !== 'string') {
      throw new Error('Expected one matching sent request. Use --request-id if there are several.');
    }
    correlationKey = saved.correlation_key;
    storeReply(db, saved.request_id, responseId, details);
  } finally {
    db.close();
  }
  console.log(`Saved producer response ${responseId}`);
  const result = await new Camunda(options.url).request<{ messageKey: string }>('/messages/publication', {
    name: 'BRFN.ProducerEvidence', correlationKey, messageId: responseId, timeToLive: 30_000,
    variables: { responseId, producerEvidence: details },
  });
  console.log(`Published ${responseId} as Camunda message ${result.messageKey}`);
}
