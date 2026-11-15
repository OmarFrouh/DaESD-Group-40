import { resolve } from 'node:path';
import { readConfig } from './config.js';
import { createDemoDatabase } from './seed-database.js';
import { openDatabase } from './storage.js';
import { migrateDatabase } from './database-migrations.js';
import { backup } from 'node:sqlite';
import { randomUUID } from 'node:crypto';

const [command, ...args] = process.argv.slice(2);
const options = new Map<string, string>();
for (let i = 0; i < args.length; i += 2) {
  const key = args[i]; const value = args[i + 1];
  if (!key || !['--profile', '--path'].includes(key) || !value || value.startsWith('--') || options.has(key)) {
    throw new Error('Usage: db:init --profile <catalog|profileId> [--path <new-file>] OR db:inspect/db:migrate [--path <file>]');
  }
  options.set(key, value);
}
const databasePath = options.has('--path') ? resolve(options.get('--path')!) : readConfig().databasePath;
if (command === 'init') {
  const profile = options.get('--profile');
  if (!profile) throw new Error('Choose --profile catalog for A intake, or one standalone B profile.');
  createDemoDatabase(databasePath, profile);
} else if (command === 'migrate' && !options.has('--profile')) {
  const connection = openDatabase(databasePath);
  try {
    const backupPath = connection.prepare('PRAGMA user_version').get()?.user_version === 1 ? databasePath + '.before-v2-' + randomUUID() + '.sqlite' : null;
    if (backupPath) await backup(connection, backupPath);
    migrateDatabase(connection);
    console.log(JSON.stringify({ migration: 'schema version 2', backupPath }));
  } finally { connection.close(); }
} else if (command !== 'inspect' || options.has('--profile')) throw new Error('Expected init, migrate or inspect.');
const db = openDatabase(databasePath, true);
try {
  const integrity = db.prepare('PRAGMA integrity_check').all();
  const foreignKeyErrors = db.prepare('PRAGMA foreign_key_check').all();
  console.log(JSON.stringify({ databasePath, metadata: db.prepare('SELECT * FROM demo_metadata ORDER BY key').all(),
    incidents: db.prepare('SELECT incident_id, revision, state, handover_mode FROM incidents').all(),
    recordCounts: db.prepare('SELECT kind, count(*) AS count FROM case_records GROUP BY kind').all(),
    integrity: integrity[0], integrityErrors: integrity.filter(row => row.integrity_check !== 'ok'), foreignKeyErrors,
  }, null, 2));
  if (integrity.length !== 1 || integrity[0]?.integrity_check !== 'ok' || foreignKeyErrors.length) process.exitCode = 1;
} finally { db.close(); }
