export type Json = null | boolean | number | string | Json[] | { [key: string]: Json };
export type JsonObject = { [key: string]: Json };
export type SaleStatus = 'available' | 'suspended' | 'unknown';
export interface Handover {
  productId: string | null;
  producerId: string | null;
  notificationResultsRef: string | null;
  orderLookupStatus: 'matched' | 'noMatches' | 'failed' | 'notRun';
  orderLinks: { orderId: string; fulfilmentStatus: string | null }[];
  riskFinding: 'confirmed' | 'noRisk' | 'undetermined';
  findings: string;
  evidenceReferences: string[];
  uncertainties: string[];
  outstandingActions: string[];
  saleStatus: SaleStatus;
}
export interface HandoverInput {
  incidentId: string;
  incidentRevision: number;
  handoverMode: 'communicationAndReview' | 'reviewOnly';
  handover: Handover;
}

export function nonblank(value: unknown, name: string): asserts value is string {
  if (typeof value !== 'string' || !value.trim()) throw new Error(`${name} must be a nonblank string.`);
}
export function revision(value: unknown): asserts value is number {
  if (!Number.isSafeInteger(value) || (value as number) < 1) throw new Error('Revision must be a positive safe integer.');
}
function object(value: unknown): asserts value is Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Expected an object.');
}
function oneOf(value: unknown, values: readonly string[]): void {
  if (typeof value !== 'string' || !values.includes(value)) throw new Error(`Expected one of: ${values.join(', ')}.`);
}

export function parseHandoverInput(value: unknown): HandoverInput {
  object(value);
  nonblank(value.incidentId, 'incidentId');
  revision(value.incidentRevision);
  oneOf(value.handoverMode, ['communicationAndReview', 'reviewOnly']);
  const h = value.handover;
  object(h);
  for (const key of ['productId', 'producerId', 'notificationResultsRef']) {
    if (h[key] !== null && typeof h[key] !== 'string') throw new Error(`${key} must be a string or null.`);
  }
  oneOf(h.orderLookupStatus, ['matched', 'noMatches', 'failed', 'notRun']);
  oneOf(h.riskFinding, ['confirmed', 'noRisk', 'undetermined']);
  oneOf(h.saleStatus, ['available', 'suspended', 'unknown']);
  if (typeof h.findings !== 'string') throw new Error('findings must be a string.');
  for (const key of ['evidenceReferences', 'uncertainties', 'outstandingActions']) {
    if (!Array.isArray(h[key]) || ![...h[key]].every((item: unknown) => typeof item === 'string')) {
      throw new Error(`${key} must be an array of strings.`);
    }
  }
  if (!Array.isArray(h.orderLinks)) throw new Error('orderLinks must be an array.');
  for (const link of h.orderLinks) {
    object(link);
    if (typeof link.orderId !== 'string' || (link.fulfilmentStatus !== null && typeof link.fulfilmentStatus !== 'string')) {
      throw new Error('Invalid order link.');
    }
  }
  // Explicitly copy contract fields: callers cannot persist accidental extra variables.
  return {
    incidentId: value.incidentId,
    incidentRevision: value.incidentRevision,
    handoverMode: value.handoverMode as HandoverInput['handoverMode'],
    handover: {
      productId: h.productId as string | null, producerId: h.producerId as string | null,
      notificationResultsRef: h.notificationResultsRef as string | null,
      orderLookupStatus: h.orderLookupStatus as Handover['orderLookupStatus'],
      orderLinks: h.orderLinks.map(link => ({ orderId: link.orderId as string, fulfilmentStatus: link.fulfilmentStatus as string | null })),
      riskFinding: h.riskFinding as Handover['riskFinding'], findings: h.findings,
      evidenceReferences: [...h.evidenceReferences as string[]], uncertainties: [...h.uncertainties as string[]],
      outstandingActions: [...h.outstandingActions as string[]], saleStatus: h.saleStatus as SaleStatus,
    },
  };
}

// Reject values JSON.stringify would silently alter, so replay comparisons cannot
// collapse undefined, NaN, dates, sparse arrays or class instances into valid input.
export function canonicalJson(value: unknown): string {
  function encode(v: unknown): string {
    if (v === null || typeof v === 'boolean' || typeof v === 'string') return JSON.stringify(v);
    if (typeof v === 'number' && Number.isFinite(v)) return JSON.stringify(v);
    if (Array.isArray(v)) {
      const items: string[] = [];
      for (let i = 0; i < v.length; i++) {
        if (!Object.hasOwn(v, i)) throw new Error('Sparse arrays are not JSON.');
        items.push(encode(v[i]));
      }
      return `[${items.join(',')}]`;
    }
    if (v && typeof v === 'object' && [Object.prototype, null].includes(Object.getPrototypeOf(v))) {
      return `{${Object.keys(v).sort().map(k => `${JSON.stringify(k)}:${encode((v as Record<string, unknown>)[k])}`).join(',')}}`;
    }
    throw new Error('Expected finite JSON data.');
  }
  return encode(value);
}
