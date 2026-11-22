import { createHash, randomUUID } from 'node:crypto';
import type { DatabaseSync, SQLInputValue } from 'node:sqlite';
import { isDeepStrictEqual } from 'node:util';

// The Camunda job payload and persisted snapshots have task-specific fields.
export type Values = Record<string, any>;
type CaseRecord = [id: string, kind: string, data: Values, links: [target: string, relation: string][]];
interface Change {
  handover?: Values;
  mode?: string;
  state?: string;
  records?: CaseRecord[];
}

export class InvalidDecision extends Error {}
export class StaleRevision extends InvalidDecision {}

function requiredText(values: Values, key: string): string {
  const value: unknown = values[key];
  if (typeof value !== 'string' || !value.trim()) throw new InvalidDecision(key + ' must contain text');
  return value.trim();
}

function stringList(values: Values, key: string): string[] {
  const value: unknown = Object.hasOwn(values, key) ? values[key] : [];
  if (!Array.isArray(value) || value.some(item => typeof item !== 'string')) {
    throw new InvalidDecision(key + ' must be a list of strings');
  }
  return value as string[];
}

function hasValue(value: unknown): boolean {
  if (Array.isArray(value)) return value.length > 0;
  if (value !== null && typeof value === 'object') return Object.keys(value).length > 0;
  return Boolean(value);
}

function newRef(prefix: string): string {
  return prefix + '-' + randomUUID().replaceAll('-', '');
}

function compareCodePoints(a: string, b: string): number {
  const left = Array.from(a);
  const right = Array.from(b);
  for (let index = 0; index < Math.min(left.length, right.length); index++) {
    const difference = left[index]!.codePointAt(0)! - right[index]!.codePointAt(0)!;
    if (difference) return difference;
  }
  return left.length - right.length;
}

// Keep the canonical JSON format used in saved receipts and concern keys.
export function encode(value: unknown): string {
  if (value === null || typeof value === 'string' || typeof value === 'boolean') return JSON.stringify(value);
  if (typeof value === 'number' && Number.isFinite(value)) return JSON.stringify(value);
  if (Array.isArray(value)) return '[' + Array.from(value, encode).join(',') + ']';
  if (typeof value === 'object' && value !== null) {
    return '{' + Object.keys(value).sort(compareCodePoints)
      .map(key => JSON.stringify(key) + ':' + encode((value as Values)[key])).join(',') + '}';
  }
  throw new InvalidDecision('Expected a JSON value');
}

function parseObject(text: string): Values {
  const value: unknown = JSON.parse(text);
  if (value === null || typeof value !== 'object' || Array.isArray(value)) {
    throw new InvalidDecision('Expected a saved JSON object');
  }
  return value as Values;
}

function initialHandover(): Values {
  return {
    productId: null, producerId: null, orderLookupStatus: 'notRun',
    orderLinks: [], riskFinding: 'undetermined', findings: '',
    evidenceReferences: [], uncertainties: [], outstandingActions: [],
    saleStatus: 'unknown', notificationResultsRef: null,
  };
}

export class AWorker {
  private operationId = '';
  private readonly lookups: Readonly<Record<string, (values: Values) => Values>> = {
    'brfn-product-lookup': values => this.lookupProduct(values),
    'brfn-producer-lookup': values => this.lookupProducer(values),
    'brfn-order-lookup': values => this.lookupOrders(values),
  };
  private readonly processHandlers: Readonly<Record<string, (values: Values, processKey: string) => Values>> = {
    'brfn-incident-open': (values, processKey) => this.openIncident(values, processKey),
    'brfn-incident-load-return': (values, processKey) => this.loadReturn(values, processKey),
    'brfn-incident-verify-b-outcome': (values, processKey) => this.verifyBOutcome(values, processKey),
  };
  private readonly caseHandlers: Readonly<Record<string, (values: Values, caseRow: Values) => Values>> = {
    'brfn-evidence-request-save': (values, caseRow) => this.saveRequest(values, caseRow),
    'brfn-producer-request-send': (values, caseRow) => this.sendRequest(values, caseRow),
    'brfn-evidence-response-save': (values, caseRow) => this.saveResponse(values, caseRow),
    'brfn-evidence-gaps-save': (values, caseRow) => this.saveGaps(values, caseRow),
    'brfn-listing-suspend': (values, caseRow) => this.suspendListing(values, caseRow),
    'brfn-incident-save-assessment': (values, caseRow) => this.saveAssessment(values, caseRow),
    'brfn-followup-decision-save': (values, caseRow) => this.saveFollowUp(values, caseRow),
    'brfn-incident-early-review-save': (values, caseRow) => this.earlyReview(values, caseRow),
  };

  readonly jobTypes = [
    'brfn-incident-open', ...Object.keys(this.lookups),
    'brfn-evidence-request-save', 'brfn-producer-request-send', 'brfn-evidence-response-save',
    'brfn-evidence-gaps-save', 'brfn-listing-suspend', 'brfn-incident-save-assessment',
    'brfn-followup-decision-save', 'brfn-incident-load-return', 'brfn-incident-early-review-save',
    'brfn-incident-verify-b-outcome',
  ];

  constructor(
    private readonly db: DatabaseSync,
    private readonly bProcessId = 'BRFN_FunctionalityB',
    private readonly earlyClosurePolicy = 'pending',
  ) {}

  isLookup(jobType: string): boolean {
    return Object.hasOwn(this.lookups, jobType);
  }

  handle(jobType: string, values: Values, jobKey: string, processKey: string): Values {
    const lookup = this.isLookup(jobType) ? this.lookups[jobType] : undefined;
    if (lookup) return lookup(values);

    this.db.exec('BEGIN IMMEDIATE');
    try {
      this.operationId = 'A:job:' + jobKey;
      const inputJson = encode(values);
      const receipt = this.get('SELECT * FROM worker_receipts WHERE job_key = ?', jobKey);
      let result: Values;
      if (receipt) {
        if (receipt.job_type !== jobType || receipt.process_instance_key !== processKey
            || encode(parseObject(receipt.input_json)) !== inputJson) {
          throw new InvalidDecision('Job key already belongs to a different operation');
        }
        result = parseObject(receipt.result_json);
      } else {
        result = this.processJob(jobType, values, processKey);
        this.run('INSERT INTO worker_receipts VALUES (?, ?, ?, ?, ?)',
          jobKey, processKey, jobType, inputJson, encode(result));
      }
      this.db.exec('COMMIT');
      return result;
    } catch (error) {
      if (this.db.isTransaction) this.db.exec('ROLLBACK');
      throw error;
    }
  }

  private processJob(jobType: string, values: Values, processKey: string): Values {
    if (Object.hasOwn(this.processHandlers, jobType)) return this.processHandlers[jobType]!(values, processKey);
    if (!Object.hasOwn(this.caseHandlers, jobType)) throw new InvalidDecision('Unknown job type ' + jobType);
    if (jobType === 'brfn-followup-decision-save' && Number.isInteger(values.reconciledRevision)) {
      values = { ...values, incidentRevision: values.reconciledRevision };
    }
    return this.caseHandlers[jobType]!(values, this.currentIncident(values, processKey));
  }

  private get(sql: string, ...params: SQLInputValue[]): Values | undefined {
    return this.db.prepare(sql).get(...params);
  }

  private all(sql: string, ...params: SQLInputValue[]): Values[] {
    return this.db.prepare(sql).all(...params);
  }

  private run(sql: string, ...params: SQLInputValue[]) {
    return this.db.prepare(sql).run(...params);
  }

  private ownedCase(values: Values, processKey: string): Values | undefined {
    return this.get(
      'SELECT i.*, a.sent_revision, a.pending_work_ref FROM incidents i '
      + 'JOIN a_incident_processes a USING (incident_id) WHERE i.incident_id = ? AND a.process_instance_key = ?',
      values.incidentId ?? null, processKey,
    );
  }

  private currentIncident(values: Values, processKey: string): Values {
    const caseRow = this.ownedCase(values, processKey);
    if (!caseRow || caseRow.state === 'closed') throw new InvalidDecision('No open incident owned by this A process instance');
    if (!Number.isInteger(values.incidentRevision) || caseRow.revision !== values.incidentRevision) {
      throw new StaleRevision('Reload the current incident before saving');
    }
    return caseRow;
  }

  private advance(caseRow: Values, event: string, details: Values, change: Change = {}): Values {
    const revision = caseRow.revision + 1;
    const snapshot = change.handover ?? parseObject(caseRow.handover_json);
    const updated = this.run(
      'UPDATE incidents SET revision = ?, handover_json = ?, handover_mode = ?, state = ? WHERE incident_id = ? AND revision = ?',
      revision, encode(snapshot), change.mode ?? caseRow.handover_mode, change.state ?? caseRow.state,
      caseRow.incident_id, caseRow.revision,
    );
    if (Number(updated.changes) !== 1) throw new StaleRevision('Incident changed before save');
    this.recordChange(caseRow.incident_id, revision, event, details, change.records ?? []);
    return { incidentRevision: revision };
  }

  private recordChange(incidentId: string, revision: number, event: string, details: Values, records: CaseRecord[]) {
    this.run(
      "INSERT INTO case_changes (incident_id, revision, operation_id, owner, change_kind, request_json, created_at) "
      + "VALUES (?, ?, ?, 'A', ?, ?, ?)",
      incidentId, revision, this.operationId, event, encode(details), new Date().toISOString(),
    );
    for (const [id, kind, data] of records) {
      this.run(
        "INSERT INTO case_records (record_id, incident_id, revision, owner, kind, data_json) VALUES (?, ?, ?, 'A', ?, ?)",
        id, incidentId, revision, kind, encode(data),
      );
    }
    for (const [id, , , links] of records) {
      for (const [target, relation] of links) {
        this.run(
          'INSERT INTO case_record_links (incident_id, source_record_id, target_record_id, relation) VALUES (?, ?, ?, ?)',
          incidentId, id, target, relation,
        );
      }
    }
  }

  private record(incidentId: string, reference: string, kind: string, owner: string | null = null, revision: number | null = null) {
    return this.get(
      'SELECT * FROM case_records WHERE incident_id = ? AND record_id = ? AND kind = ? '
      + 'AND (? IS NULL OR owner = ?) AND (? IS NULL OR revision = ?)',
      incidentId, reference, kind, owner, owner, revision, revision,
    );
  }

  private hasLink(incidentId: string, source: string, target: string, relation: string): boolean {
    return Boolean(this.get(
      'SELECT 1 FROM case_record_links WHERE incident_id = ? AND source_record_id = ? AND target_record_id = ? AND relation = ?',
      incidentId, source, target, relation,
    ));
  }
  private openIncident(values: Values, processKey: string): Values {
    const reportId = requiredText(values, 'reportId');
    const role = requiredText(values, 'reporterRole');
    const concern = requiredText(values, 'concern');
    if (!['administrator', 'customer', 'producer'].includes(role)) {
      throw new InvalidDecision('Choose a valid reporter role');
    }

    const existing = this.get(`
      SELECT a.process_instance_key, i.*, r.data_json
      FROM a_incident_processes a JOIN incidents i USING (incident_id)
      JOIN reports r ON r.incident_id = i.incident_id AND r.revision = 1
      WHERE a.report_id = ?
    `, reportId);
    const report = {
      reportId, reporterRole: role, concern,
      productReference: hasValue(values.productReference) ? values.productReference : null,
      supportingEvidence: hasValue(values.supportingEvidence) ? values.supportingEvidence : null,
    };
    let incidentId: string;
    let incidentRevision: number;
    if (existing) {
      if (
        existing.process_instance_key !== processKey
        || encode(parseObject(existing.data_json)) !== encode(report)
        || existing.revision !== 1
        || existing.state !== 'open'
      ) {
        throw new InvalidDecision('Report already belongs to a saved case. Open that case to continue.');
      }
      incidentId = existing.incident_id;
      incidentRevision = existing.revision;
    } else {
      if (hasValue(values.incidentId) || this.get(
        'SELECT 1 FROM a_incident_processes WHERE process_instance_key = ?', processKey,
      )) {
        throw new InvalidDecision('This A process already owns an incident');
      }
      incidentId = newRef('INC');
      incidentRevision = 1;
      this.run(`
        INSERT INTO incidents (incident_id, revision, state, handover_mode, handover_json)
        VALUES (?, ?, 'open', 'reviewOnly', ?)
      `, incidentId, incidentRevision, encode(initialHandover()));
      this.run(`
        INSERT INTO a_incident_processes (incident_id, process_instance_key, report_id)
        VALUES (?, ?, ?)
      `, incidentId, processKey, reportId);
      this.recordChange(incidentId, incidentRevision, 'reportRecorded', report, [
        [newRef('REPORT'), 'report', report, []],
      ]);
    }

    return {
      incidentId, incidentRevision,
      productStatus: 'unresolved', productId: null, producerStatus: 'unresolved', producerId: null,
      orderLookupStatus: 'notRun', orderLinks: [], failedLookupStage: null,
      requestId: null, responseId: null, evidenceCorrelationKey: null,
      requestNeeded: false, requestedQuestions: '', producerRequestStatus: 'notSent',
      handoverNow: false, waitForProducer: false, customerImpactPossible: false,
      riskFinding: 'undetermined', findings: '', evidenceReferences: [],
      uncertainties: [], outstandingActions: [], suspensionApproved: false,
      saleStatus: 'unknown', restrictionEvidence: null, reviewRequired: false,
      communicationRequired: false, returnToBRequired: false, handoverMode: null,
      handover: null, notificationResultsRef: null, followUpAction: null,
      followUpReason: null, followUpDecisionRef: null, lastFollowUpDecisionRef: null,
      bResult: null, functionalityBProcessId: this.bProcessId,
    };
  }

  private lookupProduct(values: Values): Values {
    const reference = hasValue(values.productReference) ? values.productReference : '';
    const row = this.get('SELECT product_id FROM products WHERE product_id = ?', reference.trim());
    return { productStatus: row ? 'identified' : 'unresolved', productId: row ? row.product_id : null };
  }

  private lookupProducer(values: Values): Values {
    const row = this.get(`
      SELECT p.producer_id FROM products p JOIN producers s USING (producer_id)
      WHERE p.product_id = ?
    `, values.productId ?? null);
    return { producerStatus: row ? 'identified' : 'unresolved', producerId: row ? row.producer_id : null };
  }

  private lookupOrders(values: Values): Values {
    if (!hasValue(values.productId)) {
      return { orderLookupStatus: 'notRun', orderLinks: [] };
    }
    const rows = this.all(`
      SELECT o.order_id, o.fulfilment_status FROM orders o JOIN order_items i USING (order_id)
      WHERE i.product_id = ? ORDER BY o.order_id
    `, values.productId);
    const orderLinks = rows.map(row => ({ orderId: row.order_id, fulfilmentStatus: row.fulfilment_status }));
    return { orderLookupStatus: orderLinks.length ? 'matched' : 'noMatches', orderLinks };
  }

  private saveRequest(values: Values, caseRow: Values): Values {
    const questions = requiredText(values, 'requestedQuestions');
    const producerId = requiredText(values, 'producerId');
    if (this.lookupProducer(values).producerId !== producerId) {
      throw new InvalidDecision('The request must go to the producer of the identified product');
    }
    const existing = this.get(`
      SELECT request_id, correlation_key, status FROM evidence_requests
      WHERE incident_id = ? AND producer_id = ? AND questions = ? AND status != 'answered'
    `, caseRow.incident_id, producerId, questions);
    if (existing) {
      return {
        incidentRevision: caseRow.revision, requestId: existing.request_id,
        evidenceCorrelationKey: existing.correlation_key,
      };
    }
    const requestId = newRef('REQ');
    const correlation = `${caseRow.incident_id}:${requestId}`;
    this.run(`
      INSERT INTO evidence_requests (request_id, incident_id, producer_id, correlation_key, questions, status)
      VALUES (?, ?, ?, ?, ?, 'saved')
    `, requestId, caseRow.incident_id, producerId, correlation, questions);
    return {
      ...this.advance(caseRow, 'producerRequestSaved', { requestId }),
      requestId, evidenceCorrelationKey: correlation,
    };
  }

  private sendRequest(values: Values, caseRow: Values): Values {
    const request = this.get(`
      SELECT r.request_id, r.status, p.contact_address
      FROM evidence_requests r LEFT JOIN a_producer_contacts p USING (producer_id)
      WHERE r.incident_id = ? AND r.request_id = ?
    `, caseRow.incident_id, values.requestId ?? null);
    if (!request) {
      throw new InvalidDecision('No saved producer request for this incident');
    }
    if (request.status !== 'saved') {
      const status = request.status === 'answered' ? 'answered' : 'sent';
      return { incidentRevision: caseRow.revision, producerRequestStatus: status };
    }
    if (!request.contact_address) {
      throw new InvalidDecision('No producer contact is configured');
    }
    this.run('INSERT INTO producer_outbox (request_id, recipient) VALUES (?, ?)', request.request_id, request.contact_address);
    this.run("UPDATE evidence_requests SET status = 'sent' WHERE request_id = ?", request.request_id);
    return {
      ...this.advance(caseRow, 'producerRequestQueued', { requestId: request.request_id }),
      producerRequestStatus: 'sent',
    };
  }

  private saveResponse(values: Values, caseRow: Values): Values {
    const responseId = requiredText(values, 'responseId');
    const details = requiredText(values, 'producerEvidence');
    const requestId = requiredText(values, 'requestId');
    const request = this.get(`
      SELECT status FROM evidence_requests WHERE incident_id = ? AND request_id = ?
    `, caseRow.incident_id, requestId);
    if (!request || !['sent', 'answered'].includes(request.status)) {
      throw new InvalidDecision('Producer reply must match a sent request on the same incident');
    }
    const inbox = this.get('SELECT request_id, details FROM producer_inbox WHERE response_id = ?', responseId);
    if (inbox && (inbox.request_id !== requestId || inbox.details !== details)) {
      throw new InvalidDecision('The reply does not match the saved producer message');
    }
    const result = {
      responseId, producerRequestStatus: 'answered',
      evidenceReferences: [...new Set([...stringList(values, 'evidenceReferences'), responseId])],
    };
    const evidence = { requestId, details };
    const existing = this.get('SELECT * FROM case_records WHERE record_id = ?', responseId);
    if (existing) {
      if (
        existing.incident_id !== caseRow.incident_id
        || existing.kind !== 'evidence'
        || encode(parseObject(existing.data_json)) !== encode(evidence)
      ) {
        throw new InvalidDecision('The response reference already identifies different evidence');
      }
      return { ...result, incidentRevision: caseRow.revision };
    }
    this.run("UPDATE evidence_requests SET status = 'answered' WHERE request_id = ?", requestId);
    this.run('UPDATE producer_inbox SET recorded_at = CURRENT_TIMESTAMP WHERE response_id = ?', responseId);
    return {
      ...result,
      ...this.advance(caseRow, 'producerEvidenceSaved', { responseId }, {
        records: [[responseId, 'evidence', evidence, []]],
      }),
    };
  }

  private saveGaps(values: Values, caseRow: Values): Values {
    const actions = [...stringList(values, 'outstandingActions')];
    if (
      (hasValue(values.evidenceGapReason) || values.producerRequestStatus === 'failed')
      && !actions.includes('contactProducer')
    ) {
      actions.push('contactProducer');
    }
    const gaps = {
      uncertainties: stringList(values, 'uncertainties'),
      outstandingActions: actions,
      reason: values.evidenceGapReason ?? null,
    };
    const snapshot = parseObject(caseRow.handover_json);
    snapshot.uncertainties = [...new Set([...snapshot.uncertainties, ...gaps.uncertainties])];
    const outstandingActions = [...new Set([...snapshot.outstandingActions, ...actions])];
    snapshot.outstandingActions = outstandingActions;
    return { ...this.advance(caseRow, 'evidenceGapsSaved', gaps, { handover: snapshot }), outstandingActions };
  }

  private suspendListing(values: Values, caseRow: Values): Values {
    const productId = requiredText(values, 'productId');
    const approvedBy = requiredText(values, 'approvedBy');
    const reason = requiredText(values, 'restrictionReason');
    const staff = this.get('SELECT can_suspend FROM staff WHERE username = ?', approvedBy);
    if (
      !staff || staff.can_suspend !== 1
      || values.approvedProductId !== productId
      || values.suspensionApproved !== true
      || values.riskFinding !== 'confirmed'
      || !this.lookupProducer(values).producerId
    ) {
      throw new InvalidDecision('A confirmed finding and authorised approval of this exact listing are required');
    }
    const reference = newRef('RESTRICTION');
    const producerId = this.lookupProducer(values).producerId;
    this.run("UPDATE products SET sale_status = 'suspended' WHERE product_id = ?", productId);
    const snapshot = parseObject(caseRow.handover_json);
    if (snapshot.productId === productId) {
      snapshot.saleStatus = 'suspended';
    }
    const record = { productId, producerId, action: 'suspended', approvedBy, reason };
    return {
      ...this.advance(caseRow, 'listingSuspended', { restrictionRef: reference }, {
        handover: snapshot,
        records: [[reference, 'containment', record, []]],
      }),
      saleStatus: 'suspended', restrictionEvidence: reference, restrictionFailed: false,
    };
  }

  private saveAssessment(values: Values, caseRow: Values): Values {
    const risk = values.riskFinding;
    if (!['confirmed', 'noRisk', 'undetermined'].includes(risk)) {
      throw new InvalidDecision('Choose a valid risk finding');
    }
    const findings = requiredText(values, 'findings');
    const uncertainties = stringList(values, 'uncertainties');
    let actions = stringList(values, 'outstandingActions');
    const evidence = stringList(values, 'evidenceReferences');
    const knownEvidence = new Set(this.all(
      "SELECT record_id FROM case_records WHERE incident_id = ? AND kind = 'evidence' AND owner = 'A'",
      caseRow.incident_id,
    ).map(row => row.record_id));
    if (!evidence.every(reference => knownEvidence.has(reference))) {
      throw new InvalidDecision('Assessment references evidence outside this incident');
    }
    const product = this.get('SELECT * FROM products WHERE product_id = ?', values.productId ?? null);
    let lookupStatus = values.orderLookupStatus;
    let links: Values[];
    if (['matched', 'noMatches'].includes(lookupStatus)) {
      const trace = this.lookupOrders(values);
      links = trace.orderLinks;
      lookupStatus = trace.orderLookupStatus;
    } else if (['failed', 'notRun'].includes(lookupStatus)) {
      links = [];
    } else {
      throw new InvalidDecision('Unknown order lookup status');
    }

    const previous = parseObject(caseRow.handover_json || '{}');
    const { outstandingActions: previousActions = [] } = previous;
    actions = [...new Set([...previousActions, ...actions])];
    const requestedWork = caseRow.pending_work_ref;
    const completedWork = values.investigationCompleted === true ? requestedWork : null;
    const investigationPending = Boolean(requestedWork && !completedWork);
    if (completedWork) {
      actions = actions.filter(action => action !== 'investigation');
    } else if (investigationPending && !actions.includes('investigation')) {
      actions.push('investigation');
    }
    if ((lookupStatus === 'failed' || hasValue(values.failedLookupStage)) && !actions.includes('traceLookup')) {
      actions.push('traceLookup');
    }
    if (['matched', 'noMatches'].includes(lookupStatus)) {
      actions = actions.filter(action => action !== 'traceLookup');
    }
    // Keep recovery tasks until staff record their resolution.
    for (const [key, action] of [
      ['clarificationReason', 'identifyProduct'], ['missingProducerReason', 'identifyProducer'],
      ['contactFailureReason', 'contactProducer'], ['restrictionFailureReason', 'reviewContainment'],
    ] as const) {
      if (hasValue(values[key]) && !actions.includes(action)) {
        actions.push(action);
      }
    }
    if (product) {
      actions = actions.filter(action => !['identifyProduct', 'identifyProducer'].includes(action));
    }
    if (values.producerRequestStatus === 'answered') {
      actions = actions.filter(action => action !== 'contactProducer');
    }
    if (values.restrictionFailed === true && !actions.includes('reviewContainment')) {
      actions.push('reviewContainment');
    }
    if (hasValue(values.restrictionEvidence) && values.restrictionFailed !== true) {
      actions = actions.filter(action => action !== 'reviewContainment');
    }
    actions = actions.filter(action => action !== 'earlyNoRiskClosurePolicy');
    const needsCommunication = (
      values.customerImpactPossible === true || actions.includes('customerCommunication')
      || (risk === 'confirmed' && !requestedWork && !hasValue(values.returnToBRequired))
    );
    let needsReview = (
      needsCommunication || actions.includes('authorisedReview')
      || Boolean(requestedWork) || values.returnToBRequired === true
    );
    const earlyEligible = (
      risk === 'noRisk' && !needsReview && actions.length === 0 && uncertainties.length === 0
      && ['matched', 'noMatches'].includes(lookupStatus)
      && this.hasEvidence(caseRow.incident_id)
    );
    if (earlyEligible && this.earlyClosurePolicy === 'reviewInB') {
      needsReview = true;
    }
    if (needsCommunication && !actions.includes('customerCommunication')) {
      actions.push('customerCommunication');
    }
    if (needsReview && !actions.includes('authorisedReview')) {
      actions.push('authorisedReview');
    }
    if (earlyEligible && this.earlyClosurePolicy === 'pending') {
      actions.push('earlyNoRiskClosurePolicy');
    }
    const mode = needsCommunication ? 'communicationAndReview' : 'reviewOnly';
    const handover = {
      productId: product ? product.product_id : null,
      producerId: product ? product.producer_id : null,
      orderLookupStatus: lookupStatus, orderLinks: links, riskFinding: risk,
      findings, evidenceReferences: evidence, uncertainties,
      saleStatus: product ? product.sale_status : 'unknown', outstandingActions: actions,
      notificationResultsRef: previous.notificationResultsRef,
    };
    const investigation = { riskFinding: risk, findings, uncertainties, evidenceReferences: evidence };
    const investigationLinks: CaseRecord[3] = [...new Set(evidence)].map(reference => [reference, 'basedOnEvidence']);
    if (completedWork) {
      investigationLinks.push([completedWork, 'fulfilsWork']);
    }
    const records: CaseRecord[] = [[newRef('INVESTIGATION'), 'investigation', investigation, investigationLinks]];
    if (lookupStatus !== 'notRun') {
      records.push([newRef('LOOKUP'), 'lookup', {
        productId: handover.productId, status: lookupStatus, orderLinks: links,
      }, []]);
    }
    const saved = this.advance(caseRow, 'assessmentSaved', handover, { handover, mode, records });
    const sentRevision = needsReview && !investigationPending ? saved.incidentRevision : null;
    this.run(`
      UPDATE a_incident_processes SET pending_work_ref = ?, sent_revision = ? WHERE incident_id = ?
    `, investigationPending ? requestedWork : null, sentRevision, caseRow.incident_id);
    return {
      ...saved,
      handover, handoverMode: mode, reviewRequired: needsReview,
      communicationRequired: needsCommunication, returnToBRequired: false,
      investigationPending,
      earlyClosureEligible: earlyEligible, earlyNoRiskClosurePolicy: this.earlyClosurePolicy,
    };
  }

  hasEvidence(incidentId: string): boolean {
    return this.get(`
      SELECT 1 FROM case_records WHERE incident_id = ? AND owner = 'A'
      AND (kind = 'evidence' OR (kind = 'report' AND length(trim(json_extract(data_json, '$.supportingEvidence'))) > 0))
      LIMIT 1
    `, incidentId) !== undefined;
  }

  canReview(username: unknown): boolean {
    return typeof username === 'string'
      && this.get('SELECT 1 FROM staff WHERE username = ? AND can_review = 1', username) !== undefined;
  }

  saveFollowUp(values: Values, caseRow: Values): Values {
    const ref = requiredText(values, 'followUpDecisionRef');
    const action = requiredText(values, 'followUpAction');
    const reason = requiredText(values, 'followUpReason');
    const owner = requiredText(values, 'followUpOwner');
    const author = requiredText(values, 'followUpAuthor');
    if (!['newInformation', 'serviceRecovered', 'urgencyChanged', 'newInvestigationStep'].includes(action)) {
      throw new InvalidDecision('Choose a valid basis for another investigation');
    }
    const previous = parseObject(caseRow.handover_json || '{}');
    const actions = [...new Set<string>([...(previous.outstandingActions ?? []), ...stringList(values, 'outstandingActions')])];
    if (this.get('SELECT 1 FROM investigation_decisions WHERE decision_ref = ?', ref)) {
      throw new InvalidDecision('Decision reference was already consumed. Record a fresh decision.');
    }
    this.run(`
      INSERT INTO investigation_decisions (decision_ref, incident_id, author, owner, action, reason)
      VALUES (?, ?, ?, ?, ?, ?)
    `, ref, caseRow.incident_id, author, owner, action, reason);
    const replacement = values.updatedProductReference;
    const productReference = (typeof replacement === 'string' && replacement.trim()) || (values.productReference ?? null);
    const saved = this.advance(caseRow, 'followUpDecisionSaved', {
      decisionRef: ref, outstandingActions: actions, productReference,
    }, { handover: { ...previous, outstandingActions: actions } });
    return { ...saved, lastFollowUpDecisionRef: ref, outstandingActions: actions, productReference };
  }

  reviewRecord(caseRow: Values, reference: unknown): Values | undefined {
    if (typeof reference !== 'string') return undefined;
    const { incident_id: incidentId, revision, sent_revision: sentRevision } = caseRow;
    const row = this.record(incidentId, reference, 'reviewDecision', 'B', revision);
    if (!row) return undefined;
    const review = parseObject(row.data_json);
    const completion = review.operatorCompletion;
    const reviewed = review.reviewedRevision;
    if (review.incidentId !== incidentId || review.savedRevision !== revision || !Number.isInteger(reviewed)
      || reviewed !== revision - 1 || (sentRevision !== null && reviewed < sentRevision)
      || review.reviewerAuthorised !== true || !this.canReview(review.reviewerId)
      || typeof review.reason !== 'string' || !review.reason.trim()
      || !completion || typeof completion !== 'object' || Array.isArray(completion)
      || completion.elementId !== 'AuthorisedReview' || completion.actorId !== review.reviewerId
      || completion.incidentId !== incidentId || completion.incidentRevision !== reviewed
      || !['auditLogKey', 'processInstanceKey', 'elementInstanceKey', 'userTaskKey'].every(key =>
        typeof completion[key] === 'string' && completion[key].trim())) {
      return undefined;
    }
    return review;
  }

  workRecord(caseRow: Values, reference: unknown): Values | undefined {
    if (typeof reference !== 'string') return undefined;
    const { incident_id: incidentId, revision } = caseRow;
    const row = this.record(incidentId, reference, 'furtherWork', 'B', revision);
    if (!row) return undefined;
    const work = parseObject(row.data_json);
    const { sourceReviewId: reviewRef, action, investigationActions: investigation, communicationActions: communication } = work;
    const executionOrder = action === 'both' ? ['investigation', 'communication'] : ['investigation'];
    if ((action !== 'investigate' && action !== 'both') || work.incidentId !== incidentId
      || work.savedRevision !== revision || work.reviewerAuthorised !== true || typeof reviewRef !== 'string'
      || !this.hasLink(incidentId, reference, reviewRef, 'authorisedBy')
      || !this.hasLink(incidentId, reviewRef, reference, 'requestsWork')
      || !Array.isArray(investigation) || investigation.length === 0
      || !Array.isArray(communication) || (communication.length > 0) !== (action === 'both')
      || !isDeepStrictEqual(work.executionOrder, executionOrder)
      || ![...investigation, ...communication].every(item => typeof item === 'string' && item.trim())) {
      return undefined;
    }
    const review = this.reviewRecord(caseRow, reviewRef);
    return review?.decision === action ? work : undefined;
  }

  retainedNotificationScope(incidentId: string, productId: string | null): [Set<string>, Set<string>, Set<string>] {
    // At closure all work is complete. Use the latest communication request
    // that the reviewer has not superseded.
    const empty: [Set<string>, Set<string>, Set<string>] = [new Set(), new Set(), new Set()];
    const row = this.get(`
      SELECT work.* FROM case_records work
      WHERE work.incident_id = ? AND work.owner = 'B' AND work.kind = 'furtherWork'
      AND json_extract(work.data_json, '$.action') IN ('both', 'communication')
      AND NOT EXISTS (
        SELECT 1 FROM case_record_links link
        JOIN case_records later ON later.incident_id = link.incident_id
          AND later.record_id = link.source_record_id
        JOIN json_each(later.data_json, '$.carriedForwardWorkRefs') carried
        WHERE link.incident_id = work.incident_id AND link.target_record_id = work.record_id
        AND link.relation = 'supersedesWork' AND later.owner = 'B' AND later.kind = 'furtherWork'
        AND later.revision > work.revision AND carried.value = work.record_id
      )
      ORDER BY work.revision DESC, work.record_id DESC LIMIT 1
    `, incidentId);
    if (!row) return empty;
    const work = parseObject(row.data_json);
    const { communicationTargetIds: targets, sourceReviewId: reviewRef } = work;
    if (!Array.isArray(targets) || targets.length === 0
      || !targets.every(target => typeof target === 'string' && target.trim())
      || typeof reviewRef !== 'string' || work.incidentId !== incidentId
      || work.savedRevision !== row.revision || work.reviewerAuthorised !== true
      || !this.hasLink(incidentId, row.record_id, reviewRef, 'authorisedBy')
      || !this.hasLink(incidentId, reviewRef, row.record_id, 'requestsWork')) {
      return empty;
    }
    const review = this.reviewRecord({ incident_id: incidentId, revision: row.revision, sent_revision: null }, reviewRef);
    if (!review || review.decision !== work.action) return empty;
    const refs = review.reviewedEvidenceReferences;
    if (!Array.isArray(refs) || !refs.every(ref => typeof ref === 'string')) return empty;

    const lookup = this.get(`
      SELECT data_json FROM case_records
      WHERE incident_id = ? AND owner = 'A' AND kind = 'lookup' AND revision < ?
      ORDER BY revision DESC, record_id DESC LIMIT 1
    `, incidentId, row.revision);
    const baseline = lookup ? parseObject(lookup.data_json) : {};
    if (baseline.productId !== productId || baseline.status !== 'matched') return empty;
    const orderLinks = baseline.orderLinks;
    if (!Array.isArray(orderLinks) || !orderLinks.every(link =>
      link && typeof link === 'object' && !Array.isArray(link) && typeof link.orderId === 'string')) {
      return empty;
    }
    const reviewedAttempts = this.all(`
      SELECT attempt.record_id FROM case_record_links link
      JOIN case_records attempt ON attempt.incident_id = link.incident_id
        AND attempt.record_id = link.target_record_id
      WHERE link.incident_id = ? AND link.source_record_id = ? AND link.relation = 'reviewEvidence'
        AND attempt.owner = 'B' AND attempt.kind = 'notificationAttempt' AND attempt.revision < ?
    `, incidentId, reviewRef, row.revision);
    const reviewedRefs = new Set<string>(refs);
    const retainedRefs = reviewedAttempts.map(attempt => attempt.record_id).filter(ref => reviewedRefs.has(ref));
    return [new Set(targets), new Set(orderLinks.map(link => link.orderId)), new Set(retainedRefs)];
  }

  communicationRecorded(caseRow: Values, snapshot: Values): boolean {
    const incidentId = caseRow.incident_id;
    const actual = this.lookupOrders(snapshot);
    if (actual.orderLookupStatus !== snapshot.orderLookupStatus || !isDeepStrictEqual(actual.orderLinks, snapshot.orderLinks)) {
      return false;
    }
    if (snapshot.orderLookupStatus === 'noMatches') {
      return this.get(`
        SELECT 1 FROM case_records r
        JOIN case_record_links l ON l.incident_id = r.incident_id AND l.source_record_id = r.record_id
        WHERE r.incident_id = ? AND r.owner = 'B' AND r.kind = 'notificationResults'
        AND json_extract(r.data_json, '$.assessmentType') = 'zeroRecipients'
        AND json_extract(r.data_json, '$.recipientCount') = 0
        AND l.relation = 'basedOnLookup'
        AND l.target_record_id = (SELECT record_id FROM case_records
          WHERE incident_id = r.incident_id AND owner = 'A' AND kind = 'lookup'
          ORDER BY revision DESC, record_id DESC LIMIT 1)
      `, incidentId) !== undefined;
    }
    if (snapshot.orderLookupStatus !== 'matched' || !hasValue(snapshot.orderLinks)) return false;
    if (!this.record(incidentId, snapshot.notificationResultsRef ?? null, 'notificationResults', 'B')) return false;

    const concern = {
      productId: snapshot.productId, riskFinding: snapshot.riskFinding, findings: snapshot.findings,
      evidenceReferences: [...new Set<string>(snapshot.evidenceReferences)].sort(compareCodePoints),
      uncertainties: [...new Set<string>(snapshot.uncertainties)].sort(compareCodePoints),
    };
    const concernKey = `CONCERN-${createHash('sha256').update(encode(concern)).digest('hex')}`;
    const orders = this.all(`
      SELECT o.order_id, o.customer_id FROM orders o JOIN order_items i USING (order_id)
      WHERE i.product_id = ? ORDER BY o.order_id
    `, snapshot.productId);
    const [targets, baselineOrders, retainedRefs] = this.retainedNotificationScope(incidentId, snapshot.productId);
    const attempts = this.all(`
      SELECT record_id, data_json FROM case_records WHERE incident_id = ? AND owner = 'B'
      AND kind = 'notificationAttempt'
      ORDER BY revision DESC, record_id DESC
    `, incidentId).map((row): [string, Values] => [row.record_id, parseObject(row.data_json)]);
    return orders.every(order => {
      const mayRetain = !targets.has(order.customer_id) && baselineOrders.has(order.order_id);
      const eligible = attempts.filter(([ref, attempt]) =>
        attempt.concernKey === concernKey || (mayRetain && retainedRefs.has(ref)));
      return this.orderContactRecorded(incidentId, order, eligible);
    });
  }

  orderContactRecorded(incidentId: string, order: Values, attempts: [string, Values][]): boolean {
    const latest = attempts.find(([, attempt]) => attempt.customerId === order.customer_id
      && Array.isArray(attempt.orderIds) && attempt.orderIds.includes(order.order_id));
    if (!latest) return false;
    const [attemptRef, attempt] = latest;
    if (attempt.status === 'accepted' || attempt.status === 'delivered') {
      // A also requires B's authorised confirmation of required work.
      // Acceptance establishes the send only.
      return true;
    }
    if (attempt.status !== 'failed') return false;
    for (const row of this.all(`
      SELECT r.record_id, r.data_json FROM case_records r JOIN case_record_links l
        ON l.incident_id = r.incident_id AND l.source_record_id = r.record_id
      WHERE r.incident_id = ? AND r.owner = 'B' AND r.kind = 'followUp'
      AND l.relation = 'priorAttempt' AND l.target_record_id = ?
      ORDER BY r.revision DESC, r.record_id DESC
    `, incidentId, attemptRef)) {
      const followUp = parseObject(row.data_json);
      if (!Object.hasOwn(followUp, 'followUpOutcome')) continue;
      const evidenceRef = followUp.followUpEvidenceRef ?? null;
      if (followUp.followUpOutcome !== 'contactEvidenced'
        || (followUp.followUpAction !== 'manualContact' && followUp.followUpAction !== 'alternateContact')
        || followUp.customerId !== order.customer_id
        || !this.hasLink(incidentId, row.record_id, evidenceRef, 'contactEvidence')) {
        return false;
      }
      const proof = this.record(incidentId, evidenceRef, 'followUp', 'B') || this.record(incidentId, evidenceRef, 'evidence', 'A');
      if (!proof) return false;
      const evidence = parseObject(proof.data_json);
      return evidence.evidenceType === 'customerContact' && evidence.customerId === order.customer_id
        && (evidence.concernKey ?? null) === (attempt.concernKey ?? null)
        && Array.isArray(evidence.orderIds) && evidence.orderIds.includes(order.order_id);
    }
    return false;
  }

  verifyBOutcome(values: Values, processKey: string): Values {
    const invalid = {
      bOutcome: 'invalid', closureVerified: false, verifiedReviewId: null,
      verifiedFurtherWorkRef: null, verifiedBRevision: null,
    };
    const caseRow = this.ownedCase(values, processKey);
    const sentRevision = values.incidentRevision;
    if (!caseRow || caseRow.state !== 'open' || !Number.isInteger(sentRevision)
      || caseRow.sent_revision !== sentRevision || caseRow.revision <= sentRevision) {
      return invalid;
    }
    const change = this.get(`
      SELECT 1 FROM case_changes WHERE incident_id = ? AND revision = ?
      AND owner = 'B' AND change_kind = 'saveAuthorisedReview'
    `, caseRow.incident_id, caseRow.revision);
    if (!change) return invalid;
    let reference = values.correctedBReference;
    let review: Values | undefined;
    let work: Values | undefined;
    if (hasValue(reference)) {
      if (typeof reference !== 'string' || !this.canReview(values.reviewedBy)) return invalid;
      reference = reference.trim();
      review = this.reviewRecord(caseRow, reference);
      work = this.workRecord(caseRow, reference);
    } else {
      const result = values.bResult;
      const revision = values.returnedRevision;
      if (!result || typeof result !== 'object' || Array.isArray(result) || result.incidentId !== caseRow.incident_id
        || !Number.isInteger(revision) || revision !== caseRow.revision) {
        return invalid;
      }
      const action = result.action;
      if (action === 'closed' && typeof result.authorisedReviewId === 'string') {
        reference = result.authorisedReviewId;
        review = this.reviewRecord(caseRow, reference);
      } else if ((action === 'investigate' || action === 'both') && typeof result.furtherWorkRef === 'string') {
        reference = result.furtherWorkRef;
        work = this.workRecord(caseRow, reference);
        if (work && work.action !== action) return invalid;
      }
    }
    if (work) {
      return { ...invalid, bOutcome: work.action, verifiedFurtherWorkRef: reference, verifiedBRevision: caseRow.revision };
    }
    const snapshot = parseObject(caseRow.handover_json);
    if (!review || review.decision !== 'closed' || review.requiredActionsComplete !== true
      || !Array.isArray(snapshot.outstandingActions) || snapshot.outstandingActions.length !== 0
      || !this.communicationRecorded(caseRow, snapshot)) {
      return invalid;
    }
    this.advance(caseRow, 'bClosureVerified', { authorisedReviewId: reference, bRevision: caseRow.revision }, { state: 'closed' });
    this.run('UPDATE a_incident_processes SET sent_revision = NULL WHERE incident_id = ?', caseRow.incident_id);
    return { ...invalid, bOutcome: 'closed', closureVerified: true, verifiedReviewId: reference };
  }

  loadReturn(values: Values, processKey: string): Values {
    const caseRow = this.ownedCase(values, processKey);
    if (!caseRow || caseRow.state !== 'open') throw new StaleRevision('The returned incident is no longer open');
    let reference = values.correctedReloadReference;
    let work: Values | undefined;
    if (hasValue(reference) && this.canReview(values.reviewedBy) && caseRow.sent_revision !== null) {
      reference = requiredText(values, 'correctedReloadReference');
      if (this.workRecord(caseRow, reference)) {
        const corrected = this.verifyBOutcome({ ...values, correctedBReference: reference }, processKey);
        if (corrected.bOutcome === 'investigate' || corrected.bOutcome === 'both') {
          work = this.workRecord(caseRow, reference);
        }
      }
    } else if (caseRow.revision === values.verifiedBRevision && (
      caseRow.sent_revision !== null || caseRow.pending_work_ref === (values.verifiedFurtherWorkRef ?? null)
    )) {
      reference = values.verifiedFurtherWorkRef;
      work = this.workRecord(caseRow, reference);
    } else {
      throw new StaleRevision('The returned incident changed. Recheck the saved B decision.');
    }
    if (!work) throw new InvalidDecision('No verified investigation request for this revision');
    this.run(`
      UPDATE a_incident_processes SET pending_work_ref = ?, sent_revision = NULL WHERE incident_id = ?
    `, reference ?? null, caseRow.incident_id);
    const snapshot = parseObject(caseRow.handover_json);
    const requiredActions = ['authorisedReview', 'investigation'];
    if (work.action === 'both') requiredActions.push('customerCommunication');
    const actions = [...new Set<string>([...snapshot.outstandingActions, ...requiredActions])];
    return {
      ...snapshot,
      incidentId: caseRow.incident_id, incidentRevision: caseRow.revision,
      handover: snapshot, handoverMode: caseRow.handover_mode,
      requestId: null, responseId: null, evidenceCorrelationKey: null,
      requestNeeded: false, requestedQuestions: '',
      producerRequestStatus: 'notSent', handoverNow: false, waitForProducer: false,
      customerImpactPossible: work.action === 'both', suspensionApproved: false,
      reviewRequired: true, communicationRequired: actions.includes('customerCommunication'),
      returnToBRequired: true, outstandingActions: actions,
      requestedInvestigation: work.investigationActions.join('\n'), investigationCompleted: false,
      restrictionFailureReason: null, restrictionFailed: false,
      contactFailureReason: null, evidenceGapReason: null,
      correctedBReference: null, correctedReloadReference: null,
    };
  }

  earlyReview(values: Values, caseRow: Values): Values {
    const snapshot = parseObject(caseRow.handover_json || '{}');
    const reviewReason = values.earlyReviewReason;
    if (this.earlyClosurePolicy !== 'reviewInA' || caseRow.state !== 'open' || snapshot.riskFinding !== 'noRisk'
      || values.earlyReviewDecision !== 'close' || !this.canReview(values.reviewedBy)
      || !Array.isArray(snapshot.outstandingActions) || snapshot.outstandingActions.length !== 0
      || !Array.isArray(snapshot.uncertainties) || snapshot.uncertainties.length !== 0
      || !this.hasEvidence(caseRow.incident_id) || !hasValue(reviewReason)
      || (typeof reviewReason === 'string' && !reviewReason.trim())) {
      return { earlyClosureStatus: 'open', earlyReviewId: null, incidentRevision: caseRow.revision };
    }
    const reason = requiredText(values, 'earlyReviewReason');
    const review = newRef('REVIEW');
    const saved = this.advance(caseRow, 'earlyClosureVerified', {
      authorisedReviewId: review, reviewerId: values.reviewedBy, reason,
    }, { state: 'closed' });
    return { ...saved, earlyClosureStatus: 'closed', earlyReviewId: review };
  }

}
