import { setTimeout as sleep } from 'node:timers/promises';
import { parseArgs } from 'node:util';
import { databasePath, openDatabase } from './a-database.js';
import { Camunda, CamundaError, completeJob } from './camunda.js';
import { AWorker } from './functionality-a.js';

const { values } = parseArgs({ options: {
  'definition-key': { type: 'string' }, url: { type: 'string' },
  'b-process-id': { type: 'string' }, 'early-closure-policy': { type: 'string', default: 'pending' },
} });
const definitionKey = values['definition-key'];
if (!definitionKey) throw new Error('Supply --definition-key for the deployed A process.');
if (!['pending', 'reviewInA', 'reviewInB'].includes(values['early-closure-policy'])) {
  throw new Error('--early-closure-policy must be pending, reviewInA, or reviewInB.');
}
if (process.env.CAMUNDA_AUTH_STRATEGY !== 'BASIC') {
  throw new Error('Set CAMUNDA_AUTH_STRATEGY=BASIC to verify authenticated staff task completion.');
}

const client = new Camunda(values.url);
const db = openDatabase(databasePath());
const worker = new AWorker(db, values['b-process-id'], values['early-closure-policy']);
let running = true;
const stop = () => { running = false; };
process.once('SIGINT', stop);
process.once('SIGTERM', stop);
console.log(`A worker watching definition ${definitionKey}`);

try {
  while (running) {
    for (const type of worker.jobTypes) {
      if (!running) break;
      try {
        for (const job of await client.activate(type)) {
          if (String(job.processDefinitionKey) === definitionKey) await completeJob(client, worker, job);
        }
      } catch (error) {
        if (!(error instanceof CamundaError)) throw error;
        console.warn(`${type}: ${error.message}`);
        await sleep(1000);
      }
    }
    await sleep(250);
  }
} finally {
  db.close();
}
