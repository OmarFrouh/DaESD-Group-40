import type { createClient } from './config.js';
import { CONTACT_REQUIRED, type CommunicationCompletionRule } from './communication-policy.js';
import { B_JOBS } from './contracts.js';
import { CommunicationWorkers } from './communication-workers.js';
import type { CaseStore } from './storage.js';

export const COMMUNICATION_TASKS = ['LoadIncident', 'AssessCommunication', 'RecordNoRecipients'] as const;
export type CommunicationTask = typeof COMMUNICATION_TASKS[number];

export function startCommunicationWorkers(client: ReturnType<typeof createClient>, store: CaseStore,
  jobTypes: Record<CommunicationTask, string> = B_JOBS, completionRule: CommunicationCompletionRule = CONTACT_REQUIRED) {
  const handlers = new CommunicationWorkers(store, completionRule);
  const definitions = [
    { task: 'LoadIncident' as const, handle: (value: unknown) => handlers.load(value) },
    { task: 'AssessCommunication' as const, handle: (value: unknown) => handlers.assess(value) },
    { task: 'RecordNoRecipients' as const, handle: (value: unknown) => handlers.recordNoRecipients(value) },
  ];
  const workers = definitions.map(({ task, handle }) => client.createJobWorker({
    jobType: jobTypes[task], workerName: `brfn-b-${task}`, maxParallelJobs: 1,
    pollTimeoutMs: 1000, pollIntervalMs: 250, jobTimeoutMs: 30_000,
    jobHandler: job => job.complete(handle(job.variables)),
  }));
  return { jobTypes: definitions.map(({ task }) => jobTypes[task]),
    stop: () => Promise.all(workers.map(w => w.stopGracefully({ waitUpToMs: 5000 }))) };
}
