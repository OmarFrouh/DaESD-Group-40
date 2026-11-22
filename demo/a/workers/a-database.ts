import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { DatabaseSync } from 'node:sqlite';

export function databasePath(env = process.env): string {
  const path = env.BRFN_DB_PATH;
  if (!path?.trim()) throw new Error('Set BRFN_DB_PATH to the initialized SQLite file');
  return resolve(path);
}

function openCatalog(path: string): DatabaseSync {
  if (!existsSync(path)) throw new Error('Initialize the shared BRFN SQLite v2 catalog before adding A’s tables.');
  const db = new DatabaseSync(path, { enableForeignKeyConstraints: true, timeout: 5000 });
  try {
    if (db.prepare('PRAGMA application_id').get()?.application_id !== 1112688206
        || db.prepare('PRAGMA user_version').get()?.user_version !== 2) {
      throw new Error('Expected the shared BRFN SQLite v2 catalog.');
    }
    return db;
  } catch (error) {
    db.close();
    throw error;
  }
}

export function openDatabase(path: string): DatabaseSync {
  const db = openCatalog(path);
  try {
    if (!db.prepare("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'a_incident_processes'").get()) {
      throw new Error('Set BRFN_DB_PATH to the shared SQLite v2 database with A’s tables installed.');
    }
    return db;
  } catch (error) {
    db.close();
    throw error;
  }
}

export function initialise(path: string): void {
  const db = openCatalog(path);
  try {
    db.exec(readFileSync(new URL('../../../database/a-schema.sql', import.meta.url), 'utf8'));
    db.exec(readFileSync(new URL('../../../database/a-seed.sql', import.meta.url), 'utf8'));
    if (db.prepare('PRAGMA integrity_check').get()?.integrity_check !== 'ok'
        || db.prepare('PRAGMA foreign_key_check').get()) {
      throw new Error('The shared SQLite database failed its integrity checks.');
    }
  } finally {
    db.close();
  }
}
