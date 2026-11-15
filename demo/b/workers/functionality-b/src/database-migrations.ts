import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import type { DatabaseSync } from 'node:sqlite';
import { PROJECT_ROOT } from './config.js';

export function migrateDatabase(db: DatabaseSync): void {
  db.exec('BEGIN IMMEDIATE');
  try {
    const version = db.prepare('PRAGMA user_version').get()?.user_version;
    if (version === 1) db.exec(readFileSync(resolve(PROJECT_ROOT, 'database/migrations/002-notification-journal.sql'), 'utf8'));
    else if (version !== 2) throw new Error('Only BRFN schema versions 1 and 2 are supported.');
    if (db.prepare('PRAGMA foreign_key_check').all().length || db.prepare('PRAGMA integrity_check').get()?.integrity_check !== 'ok') {
      throw new Error('Migration integrity checks failed.');
    }
    db.exec('COMMIT');
  } catch (error) { if (db.isTransaction) db.exec('ROLLBACK'); throw error; }
}
