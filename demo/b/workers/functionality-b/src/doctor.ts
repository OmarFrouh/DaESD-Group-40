import { existsSync } from "node:fs";
import { randomUUID } from "node:crypto";
import { B_JOBS } from "./contracts.js";
import { createClient, readConfig } from "./config.js";
import { searchAuditRecords } from "./reviewer-evidence.js";
import { COMMUNICATION_TASKS } from "./communication-registry.js";
import { NOTIFICATION_TASKS } from "./notification-registry.js";
import { REVIEW_TASKS } from "./review-registry.js";

try {
  const config = readConfig();
  const unauthenticated = await fetch(config.restAddress + "/topology", { signal: AbortSignal.timeout(10_000) });
  if (unauthenticated.status !== 401) throw new Error("The local API must reject unauthenticated requests before identity checks can be trusted.");
  const client = createClient(config);
  const topology = await client.getTopology();
  const versions = [...new Set(topology.brokers.map(broker => broker.version))];
  if (versions.length !== 1 || versions[0] !== "8.10.9") {
    throw new Error("The connected brokers do not report the pinned Camunda 8.10.9 version.");
  }
  const activation = await client.activateJobs({
    type: "brfn-setup-unused-" + randomUUID(),
    worker: "brfn-setup-doctor",
    timeout: 10_000,
    requestTimeout: -1,
    maxJobsToActivate: 1,
  });
  if (activation.jobs.length !== 0) throw new Error("Unexpected diagnostic job activation.");
  await searchAuditRecords(config);
  const authentication = await client.getAuthentication();
  console.log(JSON.stringify({
    result: "connected",
    restAddress: config.restAddress,
    runtimeVersions: versions,
    authenticatedUsername: authentication.username,
    unauthenticatedRequest: "rejected with 401",
    workerActivationApi: "reachable",
    auditLogApi: "reachable",
    databasePath: config.databasePath,
    databaseExists: existsSync(config.databasePath),
    businessJobTypes: Object.values(B_JOBS),
    implementedBusinessJobTypes: [...COMMUNICATION_TASKS, ...NOTIFICATION_TASKS, ...REVIEW_TASKS].map(task => B_JOBS[task]),
    businessHandlers: "All seven implemented; notification/review require explicit local rehearsal policies. Doctor does not check worker liveness.",
  }, null, 2));
} catch (error) {
  console.error(error instanceof Error ? error.message : "Local connectivity check failed.");
  process.exitCode = 1;
}
