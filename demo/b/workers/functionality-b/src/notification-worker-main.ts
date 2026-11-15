import { createClient, readConfig } from './config.js';
import { CaseStore } from './storage.js';
import { NotificationAdapter } from './notification-adapter.js';
import { readDemoPolicy, readSimulationControls } from './notification-policy.js';
import { startNotificationWorkers } from './notification-registry.js';

const config = readConfig(); const policy = readDemoPolicy();
const store = new CaseStore(config.databasePath); const adapter = new NotificationAdapter(config.databasePath);
const workers = startNotificationWorkers(createClient(config), config, store, adapter, policy, readSimulationControls());
console.log(JSON.stringify({ databasePath: config.databasePath, subscribedJobTypes: workers.jobTypes, policy,
  scenario: process.env.BRFN_NOTIFICATION_SCENARIO ?? 'accept-all',
  scope: 'Local simulation only. No external email. Review workers are not registered.' }, null, 2));
await new Promise<void>(resolve => { process.once('SIGINT', resolve); process.once('SIGTERM', resolve); });
try { await workers.stop(); } finally { adapter.close(); store.close(); }
