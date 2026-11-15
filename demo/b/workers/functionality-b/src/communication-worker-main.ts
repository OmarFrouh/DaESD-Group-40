import { createClient, readConfig } from './config.js';
import { startCommunicationWorkers } from './communication-registry.js';
import { CaseStore } from './storage.js';
import { readDemoPolicy } from './notification-policy.js';
import { CONTACT_REQUIRED } from './communication-policy.js';

const config = readConfig();
const store = new CaseStore(config.databasePath);
const completionRule = process.env.BRFN_NOTIFICATION_POLICY_PATH === undefined ? CONTACT_REQUIRED : readDemoPolicy().contactCompletion;
const workers = startCommunicationWorkers(createClient(config), store, undefined, completionRule);
console.log(JSON.stringify({ databasePath: config.databasePath, subscribedJobTypes: workers.jobTypes,
  scope: 'First three B workers only; send, follow-up and review handlers are not registered.' }, null, 2));
await new Promise<void>(resolve => {
  process.once('SIGINT', resolve); process.once('SIGTERM', resolve);
});
try { await workers.stop(); } finally { store.close(); }
