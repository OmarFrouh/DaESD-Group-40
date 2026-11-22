import assert from 'node:assert/strict';
import { createHash, randomUUID } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { basename, dirname, resolve } from 'node:path';
import { setTimeout } from 'node:timers/promises';
import { B_PROCESS_ID } from './contracts.js';
import { B_FORM_DIRECTORY, B_FORM_FILES, B_MODEL_PATH, createClient, PROJECT_ROOT, readConfig } from './config.js';
import { createDemoDatabase } from './seed-database.js';
import { CaseStore } from './storage.js';
import { NotificationAdapter } from './notification-adapter.js';
import { readDemoPolicy, readSimulationControls } from './notification-policy.js';
import { readReviewPolicy } from './review-policy.js';
import { startAllWorkers } from './review-registry.js';
import { readAfterIndexing } from './indexed-read.js';

// Human-operated standalone rehearsal. No API completion of human tasks here.
const [mode, ...extra] = process.argv.slice(2);
const resumeId = mode === 'resume' ? extra[0] : undefined;
assert.ok(mode === 'resume' ? extra.length === 1 && /^[0-9a-f-]{36}$/.test(resumeId ?? '') :
  ['confirmed', 'no-matches'].includes(mode ?? '') && !extra.length,
  'Usage: npm run b:standalone -- confirmed|no-matches OR resume <run-id> (explicit local policies required)');
type Deployment = Awaited<ReturnType<ReturnType<typeof createClient>['createDeployment']>>;
type Instance = Awaited<ReturnType<ReturnType<typeof createClient>['createProcessInstance']>>;
const previous = resumeId ? JSON.parse(readFileSync(resolve(PROJECT_ROOT, '.local/step7-runs', resumeId, 'run.json'), 'utf8')) as {
  runId: string; profile: string; databasePath: string; deployment: Deployment; instance: Instance; scenario: string;
  notificationPolicy: unknown; reviewPolicy: unknown; error?: string; startedAt: string } : undefined;
const profile = previous?.profile ?? mode;
assert.ok(['confirmed', 'no-matches'].includes(profile ?? ''));
const base = readConfig(); const notificationPolicy = readDemoPolicy(); const reviewPolicy = readReviewPolicy();
if (previous) {
  assert.equal(previous.runId, resumeId);
  assert.equal(previous.databasePath, resolve(PROJECT_ROOT, '.local/step7-runs', resumeId!, 'brfn-demo.sqlite'));
  assert.deepEqual(previous.notificationPolicy, notificationPolicy); assert.deepEqual(previous.reviewPolicy, reviewPolicy);
  assert.equal(previous.scenario, process.env.BRFN_NOTIFICATION_SCENARIO ?? 'accept-all', 'Resume with the original simulator scenario.');
}
const client = createClient(base);
const active = await client.searchProcessInstances({ filter: { processDefinitionId: B_PROCESS_ID, state: 'ACTIVE' }, page: { limit: 100 } },
  { consistency: { waitUpToMs: 0 } });
assert.ok(!active.page.hasMoreTotalItems && active.items.every(i => i.processInstanceKey === previous?.instance.processInstanceKey),
  'Another actual B instance is active. Finish/recover it with its original database before a fresh rehearsal.');
const runId = previous?.runId ?? randomUUID(); const directory = resolve(PROJECT_ROOT, '.local/step7-runs', runId);
const databasePath = resolve(directory, 'brfn-demo.sqlite');
assert.notEqual(databasePath, base.databasePath);
mkdirSync(directory, { recursive: true });
const resourcePaths = [B_MODEL_PATH, ...B_FORM_FILES.map(name => B_FORM_DIRECTORY + '/' + name)];
const manifestPath = resolve(PROJECT_ROOT, 'b/operational-sources.json');
const manifest = JSON.parse(readFileSync(manifestPath, 'utf8')) as {
  sources: { files: { path: string; sha256: string; currentSha256?: string }[] }[] };
const manifestFiles = manifest.sources.flatMap(source => source.files);
const resources = resourcePaths.map(path => {
  const name = basename(path);
  const resourcePath = resolve(PROJECT_ROOT, path);
  const content = readFileSync(resourcePath);
  const sha256 = createHash('sha256').update(content).digest('hex');
  const entry = manifestFiles.find(file => resolve(dirname(manifestPath), file.path) === resourcePath);
  assert.equal(sha256, entry?.currentSha256 ?? entry?.sha256, 'Expected resource changed: ' + name);
  return { name, content, sha256 };
});
const deployment = previous?.deployment ?? await client.createDeployment({ resources: resources.map(r => new File([r.content], r.name,
  { type: r.name.endsWith('.bpmn') ? 'application/xml' : 'application/json' })) });
assert.equal(deployment.processes.length, 1); assert.equal(deployment.forms.length, 3);
const definition = deployment.processes[0]!; assert.equal(definition.processDefinitionId, B_PROCESS_ID);
if (!previous) createDemoDatabase(databasePath, profile!);
const config = { ...base, databasePath }; const store = new CaseStore(databasePath); const adapter = new NotificationAdapter(databasePath);
const input = JSON.parse(readFileSync(resolve(PROJECT_ROOT, `b/examples/handover-inputs/${profile}.json`), 'utf8'));
const workers = startAllWorkers(client, config, store, adapter, notificationPolicy, reviewPolicy, readSimulationControls());
let stopped = false; process.once('SIGINT', () => { stopped = true; }); process.once('SIGTERM', () => { stopped = true; });
const reportPath = resolve(directory, 'run.json');
const report: Record<string, unknown> = { runId, profile, scenario: process.env.BRFN_NOTIFICATION_SCENARIO ?? 'accept-all', databasePath,
  scope: 'Current B model and its three Forms, using fictional data and simulated notifications.',
  resources: resources.map(({ name, sha256 }) => ({ name, sha256 })), deployment, notificationPolicy, reviewPolicy,
  startedAt: previous?.startedAt ?? new Date().toISOString(), status: 'starting', subscribedJobTypes: workers.jobTypes,
  ...(previous ? { resumedAt: new Date().toISOString(), priorRunnerError: previous.error ?? null } : {}) };
const save = () => writeFileSync(reportPath, JSON.stringify(report, null, 2)); save();
try {
  const instance = previous?.instance ?? await client.createProcessInstance({ processDefinitionKey: definition.processDefinitionKey, variables: input });
  report.instance = instance; report.status = 'waitingForHumanTasks'; save();
  console.log(JSON.stringify({ runId, databasePath, deploymentKey: deployment.deploymentKey, definition, instance,
    next: 'Complete the actual Forms in local Tasklist; inspect this instance in Operate.', reportPath }, null, 2));
  while (!stopped) {
    const state = await readAfterIndexing(() => client.getProcessInstance({ processInstanceKey: instance.processInstanceKey }, { consistency: { waitUpToMs: 0 } }));
    if (state.state === 'COMPLETED') {
      const variables = await client.searchVariables({ filter: { processInstanceKey: instance.processInstanceKey, scopeKey: instance.processInstanceKey },
        page: { limit: 100 } }, { consistency: { waitUpToMs: 0 } });
      const result: Record<string, unknown> = {};
      for (const v of variables.items) { const full = v.isTruncated ? await client.getVariable({ variableKey: v.variableKey }, { consistency: { waitUpToMs: 0 } }) : v;
        result[v.name] = JSON.parse(full.value); }
      // Search indexing can lag the instance-completed record.
      if (!result.bResult) { await setTimeout(500); continue; }
      const bResult = result.bResult as Record<string, unknown>; const snapshot = store.readCase(input.incidentId)!;
      assert.equal(bResult.incidentId, input.incidentId); assert.equal(result.incidentRevision, snapshot.incident.incidentRevision);
      const reference = bResult.action === 'closed' ? bResult.authorisedReviewId : bResult.furtherWorkRef;
      assert.ok(['closed', 'investigate', 'both'].includes(String(bResult.action)));
      assert.ok(snapshot.records.some(r => r.recordId === reference && r.revision === result.incidentRevision));
      assert.equal(snapshot.incident.state, 'open', 'A must independently verify before closing.');
      report.status = 'completedAndVerified'; report.variables = result; report.caseSnapshot = snapshot; report.finishedAt = new Date().toISOString(); save();
      console.log(JSON.stringify({ result: report.status, bResult, incidentRevision: result.incidentRevision, reportPath })); break;
    }
    assert.equal(state.state, 'ACTIVE', 'Rehearsal instance did not complete normally.');
    await setTimeout(1000);
  }
  if (stopped) { report.status = 'interruptedOpenCasePreserved'; save(); }
} catch (error) {
  report.status = 'failedOpenCasePreserved'; report.error = error instanceof Error ? error.message : String(error); save(); throw error;
} finally { await workers.stop(); adapter.close(); store.close(); }
