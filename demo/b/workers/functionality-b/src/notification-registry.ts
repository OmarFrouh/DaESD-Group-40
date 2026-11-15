import { B_JOBS } from './contracts.js';
import { startCommunicationWorkers } from './communication-registry.js';
import { NotificationWorkers } from './notification-workers.js';
import { completionEvidenceRetry, readOperatorCompletion } from './operator-completion.js';
import type { createClient, LocalConfig } from './config.js';
import type { CaseStore } from './storage.js';
import type { NotificationAdapter, SimulationControl } from './notification-adapter.js';
import type { DemoPolicy } from './notification-policy.js';
import { parseHandoverInput } from './case-data.js';

export const NOTIFICATION_TASKS = ['SendAndRecord', 'RecordFollowUp'] as const;
export function startNotificationWorkers(client: ReturnType<typeof createClient>, config: LocalConfig, store: CaseStore,
  adapter: NotificationAdapter, policy: DemoPolicy, controls: Partial<Record<string, SimulationControl>> = {},
  jobTypes: Record<'LoadIncident' | 'AssessCommunication' | 'RecordNoRecipients' | typeof NOTIFICATION_TASKS[number], string> = B_JOBS) {
  const first = startCommunicationWorkers(client, store, jobTypes, policy.contactCompletion);
  const handlers = new NotificationWorkers(store, adapter, policy, controls);
  const workers = NOTIFICATION_TASKS.map(task => client.createJobWorker({ jobType: jobTypes[task], workerName: `brfn-b-${task}`,
    maxParallelJobs: 1, pollTimeoutMs: 1000, pollIntervalMs: 250, jobTimeoutMs: 30_000,
    jobHandler: async job => {
      const value = job.variables as Record<string, unknown>;
      try {
        const completion = await readOperatorCompletion(config, job.processInstanceKey,
          task === 'SendAndRecord' ? 'PrepareCommunication' : 'FollowUpContact', task === 'SendAndRecord' ? value.bMessageDraft : value.bFollowUpSubmission,
          job.elementInstanceKey, parseHandoverInput(value));
        return job.complete(task === 'SendAndRecord' ? handlers.send(value, completion) : handlers.followUp(value, completion));
      } catch (error) {
        const retry = completionEvidenceRetry(error, job.retries);
        if (retry) return job.fail(retry);
        const failure = { route: 'recover', diagnosticCode: 'operatorEvidenceUnavailable', diagnosticMessage: 'The actual native task submission/completing actor could not be uniquely verified.' };
        return job.complete(task === 'SendAndRecord' ? { bSend: failure } : { bFollowUp: failure });
      }
    },
  }));
  return { jobTypes: [...first.jobTypes, ...NOTIFICATION_TASKS.map(t => jobTypes[t])],
    stop: () => Promise.all([first.stop(), ...workers.map(w => w.stopGracefully({ waitUpToMs: 5000 }))]) };
}
