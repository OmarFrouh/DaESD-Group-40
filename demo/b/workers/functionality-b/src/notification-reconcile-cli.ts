import { readConfig } from './config.js';
import { readDemoPolicy } from './notification-policy.js';
import { NotificationAdapter } from './notification-adapter.js';

const options = new Map<string, string>(); const args = process.argv.slice(2);
for (let i = 0; i < args.length; i += 2) {
  const key = args[i]; const value = args[i + 1];
  if (!key || !['--operation', '--outcome', '--explanation'].includes(key) || !value?.trim() || options.has(key)) {
    throw new Error('Use --operation <id> --outcome accepted|failed --explanation <fictional resolution evidence>.');
  }
  options.set(key, value);
}
const policy = readDemoPolicy(); const config = readConfig();
const operation = options.get('--operation'); const outcome = options.get('--outcome'); const explanation = options.get('--explanation');
if (!operation || !explanation || (outcome !== 'accepted' && outcome !== 'failed')) throw new Error('An explicit operation, terminal outcome and explanation are required.');
const adapter = new NotificationAdapter(config.databasePath);
try { console.log(JSON.stringify(adapter.reconcile(operation, outcome, { explanation, source: 'explicitLocalSimulationCli', policyId: policy.policyId }), null, 2)); }
finally { adapter.close(); }
