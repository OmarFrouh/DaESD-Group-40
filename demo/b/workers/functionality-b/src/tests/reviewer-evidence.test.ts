import { strict as assert } from "node:assert";
import { test } from "node:test";
import { CompletionEvidencePending, decodeAuditPage, selectTrustedCompletion, type CompletionAuditRecord } from "../reviewer-evidence.js";
import { completionEvidenceRetry } from "../operator-completion.js";

const scope = { processInstanceKey: "1001", elementInstanceKey: "1002", userTaskKey: "1003" };
const evidence: CompletionAuditRecord = {
  ...scope,
  auditLogKey: "1-1004",
  entityType: "USER_TASK",
  operationType: "COMPLETE",
  category: "USER_TASKS",
  result: "SUCCESS",
  actorType: "USER",
  actorId: "demo",
  timestamp: "2026-11-11T09:00:00Z",
};

test("selects authenticated completion for the exact process and task occurrence", () => {
  const selected = selectTrustedCompletion([evidence], scope);
  assert.equal(selected.actorId, "demo");
  assert.equal(selected.auditLogKey, "1-1004");
  assert.equal(selected.userTaskKey, scope.userTaskKey);
});

const invalid: Record<string, Partial<CompletionAuditRecord>> = {
  "another process": { processInstanceKey: "2001" },
  "another element occurrence": { elementInstanceKey: "2002" },
  "another user task": { userTaskKey: "2003" },
  "an assignment rather than completion": { operationType: "ASSIGN" },
  "a failed completion": { result: "FAIL" },
  "a service-client actor": { actorType: "CLIENT" },
  "an anonymous actor": { actorType: "ANONYMOUS" },
  "a missing actor": { actorId: null },
  "a blank actor": { actorId: "  " },
  "a missing audit reference": { auditLogKey: "" },
  "an invalid timestamp": { timestamp: "not-a-timestamp" },
};
for (const [name, change] of Object.entries(invalid)) {
  test("rejects " + name, () => {
    assert.throws(() => selectTrustedCompletion([{ ...evidence, ...change }], scope));
  });
}
test("missing and ambiguous completion evidence remain unresolved", () => {
  assert.throws(() => selectTrustedCompletion([], scope), CompletionEvidencePending);
  assert.throws(() => selectTrustedCompletion([evidence, { ...evidence, auditLogKey: "1-1005" }], scope),
    { message: "Multiple authenticated completion records match this task occurrence." });
});

test("only pending evidence uses the bounded job retry", () => {
  const pending = new CompletionEvidencePending("Waiting for this task's audit record.");
  assert.deepEqual(completionEvidenceRetry(pending, 3),
    { retries: 2, retryBackOff: 1000, errorMessage: pending.message });
  assert.equal(completionEvidenceRetry(pending, 1), undefined);
  assert.equal(completionEvidenceRetry(new Error("Conflicting completion records."), 3), undefined);
});

test("conflicting successful completions cannot be hidden by filtering out an untrusted actor", () => {
  for (const change of [{ actorType: "CLIENT" }, { actorType: "ANONYMOUS" }, { actorId: null }]) {
    assert.throws(() => selectTrustedCompletion([evidence, { ...evidence, ...change, auditLogKey: "1-1005" }], scope));
  }
});

test("decodes the observed composite audit key without rewriting the evidence", () => {
  const page = decodeAuditPage({ items: [evidence], page: { totalItems: 1, hasMoreTotalItems: false } });
  assert.equal(page.records[0]?.auditLogKey, "1-1004");
  assert.equal(selectTrustedCompletion(page.records, scope).actorId, "demo");
});

test("rejects missing actor fields, numeric audit-key substitutions and malformed pagination", () => {
  const page = (record: unknown) => ({ items: [record], page: { totalItems: 1, hasMoreTotalItems: false } });
  const { actorType, ...missing } = evidence;
  assert.throws(() => decodeAuditPage(page(missing)));
  assert.throws(() => decodeAuditPage(page({ ...evidence, auditLogKey: "1004" })));
  assert.throws(() => decodeAuditPage({ items: [evidence], page: { totalItems: 0 } }));
});
