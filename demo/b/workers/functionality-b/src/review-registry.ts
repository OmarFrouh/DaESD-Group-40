import { B_JOBS } from './contracts.js';
import { startNotificationWorkers } from './notification-registry.js';
import { ReviewWorkers } from './review-workers.js';
import { completionEvidenceRetry, readOperatorCompletion } from './operator-completion.js';
import { parseHandoverInput } from './case-data.js';
import type { createClient, LocalConfig } from './config.js';
import type { CaseStore } from './storage.js';
import type { NotificationAdapter, SimulationControl } from './notification-adapter.js';
import type { DemoPolicy } from './notification-policy.js';
import { assertMatchingPolicies, type ReviewPolicy } from './review-policy.js';

export const REVIEW_TASKS = ['AssembleReview', 'ValidateAndSaveReview'] as const;
export function startAllWorkers(client: ReturnType<typeof createClient>, config: LocalConfig, store: CaseStore,
  adapter: NotificationAdapter, notificationPolicy: DemoPolicy, reviewPolicy: ReviewPolicy,
  controls: Partial<Record<string, SimulationControl>> = {}, jobTypes: Record<keyof typeof B_JOBS, string> = B_JOBS) {
  assertMatchingPolicies(notificationPolicy, reviewPolicy);
  const first = startNotificationWorkers(client, config, store, adapter, notificationPolicy, controls, jobTypes);
  const review = new ReviewWorkers(store, reviewPolicy);
  const workers = REVIEW_TASKS.map(task => client.createJobWorker({ jobType: jobTypes[task], workerName: `brfn-b-${task}`,
    maxParallelJobs: 1, pollTimeoutMs: 1000, pollIntervalMs: 250, jobTimeoutMs: 60_000,
    jobHandler: async job => {
      if (task === 'AssembleReview') return job.complete(review.assemble(job.variables));
      try {
        const value = job.variables as Record<string, unknown>;
        const completion = await readOperatorCompletion(config, job.processInstanceKey, 'AuthorisedReview', value.bReviewSubmission,
          job.elementInstanceKey, parseHandoverInput(value));
        return job.complete(review.review(value, completion));
      } catch (error) {
        const retry = completionEvidenceRetry(error, job.retries);
        if (retry) return job.fail(retry);
        return job.complete({ bReview: { route: 'recover', diagnosticCode: 'reviewerEvidenceUnavailable',
          diagnosticMessage: 'The actual completing reviewer/task occurrence could not be uniquely verified.', feedback: 'Repair the native review completion evidence before continuing.' } });
      }
    },
  }));
  return { jobTypes: [...first.jobTypes, ...REVIEW_TASKS.map(task => jobTypes[task])],
    stop: () => Promise.all([first.stop(), ...workers.map(w => w.stopGracefully({ waitUpToMs: 5000 }))]) };
}
