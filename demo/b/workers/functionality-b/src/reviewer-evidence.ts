import { ElementInstanceKey, ProcessInstanceKey, UserTaskKey } from "@camunda8/orchestration-cluster-api";
import type { LocalConfig } from "./config.js";

export interface CompletionScope {
  processInstanceKey: string;
  elementInstanceKey: string;
  userTaskKey: string;
}

export interface CompletionAuditRecord {
  auditLogKey: string;
  processInstanceKey: string | null;
  elementInstanceKey: string | null;
  userTaskKey: string | null;
  entityType: string;
  operationType: string;
  result: string;
  category: string;
  actorType: string | null;
  actorId: string | null;
  timestamp: string;
}

export class CompletionEvidencePending extends Error {}

export function selectTrustedCompletion(records: readonly CompletionAuditRecord[], scope: CompletionScope) {
  const matches = records.filter(record =>
    record.processInstanceKey === scope.processInstanceKey &&
    record.elementInstanceKey === scope.elementInstanceKey &&
    record.userTaskKey === scope.userTaskKey &&
    record.entityType === "USER_TASK" && record.operationType === "COMPLETE" &&
    record.category === "USER_TASKS" && record.result === "SUCCESS");
  if (matches.length === 0) {
    throw new CompletionEvidencePending("The authenticated completion record is not indexed yet.");
  }
  if (matches.length > 1) {
    throw new Error("Multiple authenticated completion records match this task occurrence.");
  }
  const record = matches[0];
  // Establish uniqueness before checking actor trust: a second successful
  // completion must not disappear merely because its actor is untrusted.
  if (!record || record.actorType !== "USER" || typeof record.actorId !== "string" ||
      !record.actorId.trim() || !record.auditLogKey.trim() || !Number.isFinite(Date.parse(record.timestamp))) {
    throw new Error("Authenticated completion evidence is incomplete.");
  }
  return {
    actorId: record.actorId,
    auditLogKey: record.auditLogKey,
    timestamp: record.timestamp,
    ...scope,
  };
}

function object(value: unknown): Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error("Audit API returned an invalid object.");
  }
  return value as Record<string, unknown>;
}

function text(value: unknown, field: string): string {
  if (typeof value !== "string" || !value.trim()) throw new Error("Invalid audit field: " + field);
  return value;
}

function nullableText(value: unknown, field: string): string | null {
  return value === null ? null : text(value, field);
}

function key(value: unknown, field: string): string | null {
  const result = nullableText(value, field);
  if (result !== null && !/^[0-9]+$/.test(result)) throw new Error("Invalid audit key: " + field);
  return result;
}

// Observed 8.10.9 audit keys are composite (e.g. "1-1872"). SDK 10.0.1
// incorrectly validates them as numeric broker keys. Decode this endpoint
// explicitly, retaining the original audit key and all identity/scope checks.
// SDK validation remains strict for every endpoint using the SDK client.
export function decodeAuditPage(value: unknown) {
  const response = object(value);
  const page = object(response.page);
  if (!Array.isArray(response.items) || typeof page.totalItems !== "number" ||
      !Number.isSafeInteger(page.totalItems) || page.totalItems < response.items.length ||
      typeof page.hasMoreTotalItems !== "boolean") {
    throw new Error("Audit API returned invalid pagination.");
  }
  const records: CompletionAuditRecord[] = response.items.map(value => {
    const row = object(value);
    const auditLogKey = text(row.auditLogKey, "auditLogKey");
    if (!/^[0-9]+-[0-9]+$/.test(auditLogKey)) throw new Error("Invalid composite auditLogKey.");
    const timestamp = text(row.timestamp, "timestamp");
    if (!Number.isFinite(Date.parse(timestamp))) throw new Error("Invalid audit timestamp.");
    return {
      auditLogKey,
      timestamp,
      processInstanceKey: key(row.processInstanceKey, "processInstanceKey"),
      elementInstanceKey: key(row.elementInstanceKey, "elementInstanceKey"),
      userTaskKey: key(row.userTaskKey, "userTaskKey"),
      entityType: text(row.entityType, "entityType"),
      operationType: text(row.operationType, "operationType"),
      result: text(row.result, "result"),
      category: text(row.category, "category"),
      actorType: nullableText(row.actorType, "actorType"),
      actorId: nullableText(row.actorId, "actorId"),
    };
  });
  return { records, totalItems: page.totalItems, hasMore: page.hasMoreTotalItems };
}

export async function searchAuditRecords(config: LocalConfig, scope?: CompletionScope) {
  const filter = scope ? {
    processInstanceKey: ProcessInstanceKey.assumeExists(scope.processInstanceKey),
    elementInstanceKey: ElementInstanceKey.assumeExists(scope.elementInstanceKey),
    userTaskKey: UserTaskKey.assumeExists(scope.userTaskKey),
    entityType: "USER_TASK", operationType: "COMPLETE", result: "SUCCESS",
  } : {};
  const response = await fetch(config.restAddress + "/audit-logs/search", {
    method: "POST",
    headers: {
      "content-type": "application/json",
      authorization: "Basic " + Buffer.from(config.username + ":" + config.password).toString("base64"),
    },
    body: JSON.stringify({ filter, page: { limit: scope ? 100 : 1 } }),
    signal: AbortSignal.timeout(10_000),
  });
  if (!response.ok) throw new Error("Audit API HTTP " + response.status);
  return decodeAuditPage(await response.json());
}

// Scope must come from engine task/instance lookup, not editable Form values.
// This proves identity only. Business review authority is checked separately.
export async function readTrustedCompletion(config: LocalConfig, scope: CompletionScope) {
  const page = await searchAuditRecords(config, scope);
  if (page.hasMore || page.totalItems > page.records.length) {
    throw new Error("Completion audit evidence is truncated; no reviewer identity can be inferred.");
  }
  return selectTrustedCompletion(page.records, scope);
}
