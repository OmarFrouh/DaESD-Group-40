import { setTimeout as wait } from 'node:timers/promises';
import { InvalidDecision, type AWorker, type Values } from './functionality-a.js';

const DEFAULT_URL = 'http://127.0.0.1:8080/v2';

export interface ActivatedJob {
  type: string;
  jobKey: string;
  processInstanceKey: string;
  processDefinitionKey: string;
  retries: number;
  variables: Values;
}

interface Task {
  processInstanceKey: string;
  elementInstanceKey: string;
  userTaskKey: string;
  completionDate: string;
}

export interface JobClient {
  request(route: string, payload: Values): Promise<unknown>;
  task(processKey: string, elementId: string): Promise<Task | undefined>;
  completionActor(task: Task): Promise<string | undefined>;
}

export class CamundaError extends Error {}

export class Camunda implements JobClient {
  private readonly baseUrl: string;
  private readonly headers = new Headers({ 'Content-Type': 'application/json' });

  constructor(url = process.env.CAMUNDA_REST_ADDRESS ?? DEFAULT_URL, env = process.env) {
    const endpoint = new URL(url);
    if (!['http:', 'https:'].includes(endpoint.protocol)
        || !['127.0.0.1', 'localhost', '[::1]'].includes(endpoint.hostname)
        || endpoint.username || endpoint.password || endpoint.search || endpoint.hash) {
      throw new Error('Use a loopback Camunda URL without embedded credentials.');
    }
    this.baseUrl = endpoint.toString().replace(/\/+$/, '');
    if (env.CAMUNDA_AUTH_STRATEGY === 'BASIC') {
      const credentials = `${env.CAMUNDA_BASIC_AUTH_USERNAME ?? 'demo'}:${env.CAMUNDA_BASIC_AUTH_PASSWORD ?? 'demo'}`;
      this.headers.set('Authorization', `Basic ${Buffer.from(credentials).toString('base64')}`);
    }
  }

  async request<T = unknown>(route: string, payload: Values): Promise<T> {
    let response: Response;
    try {
      response = await fetch(this.baseUrl + route, {
        method: 'POST', body: JSON.stringify(payload), headers: this.headers,
        signal: AbortSignal.timeout(12_000), redirect: 'error',
      });
    } catch (error) {
      throw new CamundaError(`Camunda request to ${route} failed`, { cause: error });
    }
    const body = await response.text();
    if (!response.ok) throw new CamundaError(`Camunda HTTP ${response.status}: ${body}`);
    return (body ? JSON.parse(body) : undefined) as T;
  }

  async activate(type: string): Promise<ActivatedJob[]> {
    const result = await this.request<{ jobs?: ActivatedJob[] }>('/jobs/activation', {
      type, worker: 'brfn-functionality-a', timeout: 10_000,
      maxJobsToActivate: 1, requestTimeout: 250,
    });
    return result.jobs ?? [];
  }

  async task(processKey: string, elementId: string): Promise<Task | undefined> {
    const result = await this.request<{ items: Task[] }>('/user-tasks/search', {
      filter: { processInstanceKey: processKey, elementId, state: 'COMPLETED' },
      sort: [{ field: 'completionDate', order: 'DESC' }],
    });
    return result.items[0];
  }

  async completionActor(task: Task): Promise<string | undefined> {
    if (!this.headers.has('Authorization')) return undefined;
    const scope = {
      processInstanceKey: task.processInstanceKey,
      elementInstanceKey: task.elementInstanceKey,
      userTaskKey: task.userTaskKey,
    };
    const audit = { entityType: 'USER_TASK', operationType: 'COMPLETE', result: 'SUCCESS' };
    const result = await this.request<{ items: Values[]; page: { hasMoreTotalItems: boolean } }>('/audit-logs/search', {
      filter: { ...scope, ...audit }, page: { limit: 2 },
    });
    const entry = result.items.length === 1 && !result.page.hasMoreTotalItems ? result.items[0] : undefined;
    if (entry && Object.entries({ ...scope, ...audit, category: 'USER_TASKS', actorType: 'USER' })
      .every(([key, value]) => entry[key] === value) && typeof entry.actorId === 'string') {
      return entry.actorId;
    }
    return undefined;
  }
}

const STORAGE_JOBS = new Set([
  'brfn-incident-open', 'brfn-evidence-request-save', 'brfn-evidence-response-save',
  'brfn-evidence-gaps-save', 'brfn-incident-save-assessment', 'brfn-followup-decision-save',
  'brfn-incident-load-return',
]);

const STAFF_TASKS: Readonly<Record<string, [elementId: string, actorField: string]>> = {
  'brfn-listing-suspend': ['ApproveRestriction', 'approvedBy'],
  'brfn-incident-early-review-save': ['DecideEarlyClosure', 'reviewedBy'],
  'brfn-followup-decision-save': ['ReviewFollowUp', 'followUpAuthor'],
};

async function staffActor(client: JobClient, job: ActivatedJob, element: string): Promise<string | undefined> {
  for (let attempt = 0; attempt < 8; attempt++) {
    let task = await client.task(job.processInstanceKey, element);
    if (job.type === 'brfn-followup-decision-save') {
      const recovery = await client.task(job.processInstanceKey, 'RecoverFollowUpDecision');
      if (recovery && (!task || recovery.completionDate > task.completionDate)) task = recovery;
    }
    if (task) {
      const actor = await client.completionActor(task);
      if (actor) return actor;
    }
    await wait(250);
  }
  return undefined;
}

export async function completeJob(client: JobClient, worker: AWorker, job: ActivatedJob): Promise<void> {
  const { type, jobKey, processInstanceKey, retries } = job;
  const route = `/jobs/${jobKey}`;
  let values = job.variables;
  let staffTask = Object.hasOwn(STAFF_TASKS, type) ? STAFF_TASKS[type] : undefined;
  if (type === 'brfn-incident-verify-b-outcome' || type === 'brfn-incident-load-return') {
    values = { ...values, reviewedBy: null };
    if (type === 'brfn-incident-verify-b-outcome' && values.correctedBReference) staffTask = ['ResolveBContract', 'reviewedBy'];
    if (type === 'brfn-incident-load-return' && values.correctedReloadReference) staffTask = ['RecoverReload', 'reviewedBy'];
  }
  if (staffTask) {
    const [element, field] = staffTask;
    const actor = await staffActor(client, job, element);
    if (!actor) {
      await client.request(`${route}/failure`, {
        retries: Math.max(0, retries - 1), retryBackOff: 1000,
        errorMessage: 'Waiting for the authenticated staff task completion',
      });
      return;
    }
    values = { ...values, [field]: actor };
  }

  let result: Values;
  try {
    result = worker.handle(type, values, jobKey, processInstanceKey);
  } catch (error) {
    const sqliteError = error instanceof Error && 'code' in error && error.code === 'ERR_SQLITE_ERROR';
    if (!(error instanceof InvalidDecision) && !sqliteError) throw error;
    const errorMessage = error.message;
    const variables: Values = { recoveryError: errorMessage };
    let errorCode: string | undefined;
    if (worker.isLookup(type) && sqliteError) {
      errorCode = 'LOOKUP_UNAVAILABLE';
      const stage = type.replace(/^brfn-|-lookup$/g, '');
      Object.assign(variables, { failedLookupStage: stage, orderLookupStatus: stage === 'order' ? 'failed' : 'notRun' });
    } else if (STORAGE_JOBS.has(type)) {
      errorCode = 'STORAGE_UNAVAILABLE';
    } else if (type === 'brfn-producer-request-send') {
      errorCode = 'PRODUCER_REQUEST_FAILED';
      variables.producerRequestStatus = 'failed';
    } else if (type === 'brfn-listing-suspend') {
      errorCode = 'RESTRICTION_FAILED';
      variables.restrictionFailed = true;
    }
    if (errorCode) {
      await client.request(`${route}/error`, { errorCode, errorMessage, variables });
    } else {
      await client.request(`${route}/failure`, {
        retries: sqliteError ? Math.max(0, retries - 1) : 0, retryBackOff: 500, errorMessage,
      });
    }
    console.log(`${processInstanceKey} ${type}: ${errorMessage}`);
    return;
  }
  await client.request(`${route}/completion`, { variables: result });
  console.log(`${processInstanceKey} ${type}: completed`);
}
