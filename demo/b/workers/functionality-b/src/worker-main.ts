import { createClient, readConfig } from './config.js';
import { CaseStore } from './storage.js';
import { NotificationAdapter } from './notification-adapter.js';
import { readDemoPolicy, readSimulationControls } from './notification-policy.js';
import { readReviewPolicy } from './review-policy.js';
import { startAllWorkers } from './review-registry.js';

const config = readConfig(); const notificationPolicy = readDemoPolicy(); const reviewPolicy = readReviewPolicy();
const store = new CaseStore(config.databasePath); const adapter = new NotificationAdapter(config.databasePath);
const workers = startAllWorkers(createClient(config), config, store, adapter, notificationPolicy, reviewPolicy, readSimulationControls());
console.log(JSON.stringify({ databasePath: config.databasePath, subscribedJobTypes: workers.jobTypes, notificationPolicy, reviewPolicy,
  scope: 'All seven B handlers; explicitly configured fictional local rehearsal. A verifies and closes the case.' }, null, 2));
await new Promise<void>(resolve => { process.once('SIGINT', resolve); process.once('SIGTERM', resolve); });
try { await workers.stop(); } finally { adapter.close(); store.close(); }
