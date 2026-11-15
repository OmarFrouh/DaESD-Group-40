import { randomUUID } from "node:crypto";
import { setTimeout } from "node:timers/promises";
import { ElementId, ProcessDefinitionId } from "@camunda8/orchestration-cluster-api";
import { createClient, readConfig } from "./config.js";
import { readTrustedCompletion } from "./reviewer-evidence.js";

const config = readConfig();
const client = createClient(config);
const suffix = randomUUID().replaceAll("-", "");
const processId = "BRFN_SetupProbe_" + suffix;
const jobType = "brfn-setup-probe-" + suffix;
const xml = `<?xml version="1.0" encoding="UTF-8"?>
<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL"
 xmlns:zeebe="http://camunda.org/schema/zeebe/1.0" targetNamespace="urn:brfn:setup">
 <bpmn:process id="${processId}" isExecutable="true">
  <bpmn:startEvent id="Start"/>
  <bpmn:serviceTask id="ConnectionProbe"><bpmn:extensionElements><zeebe:taskDefinition type="${jobType}"/></bpmn:extensionElements></bpmn:serviceTask>
  <bpmn:userTask id="ReviewProbe"><bpmn:extensionElements><zeebe:userTask/></bpmn:extensionElements></bpmn:userTask>
  <bpmn:endEvent id="End"/>
  <bpmn:sequenceFlow id="F1" sourceRef="Start" targetRef="ConnectionProbe"/>
  <bpmn:sequenceFlow id="F2" sourceRef="ConnectionProbe" targetRef="ReviewProbe"/>
  <bpmn:sequenceFlow id="F3" sourceRef="ReviewProbe" targetRef="End"/>
 </bpmn:process>
</bpmn:definitions>`;

let handled = 0;
const worker = client.createJobWorker({
  jobType,
  workerName: "brfn-local-setup-probe",
  maxParallelJobs: 1,
  pollTimeoutMs: 1000,
  pollIntervalMs: 100,
  jobTimeoutMs: 10_000,
  jobHandler: job => {
    handled++;
    return job.complete({ setupProbeComplete: true });
  },
});

async function waitFor<T>(read: () => Promise<T | undefined>, label: string): Promise<T> {
  const deadline = Date.now() + 30_000;
  while (Date.now() < deadline) {
    const value = await read();
    if (value !== undefined) return value;
    await setTimeout(500);
  }
  throw new Error("Timed out waiting for " + label);
}

try {
  await client.createDeployment({ resources: [new File([xml], processId + ".bpmn", { type: "application/xml" })] });
  const started = await client.createProcessInstance({ processDefinitionId: ProcessDefinitionId.assumeExists(processId) });
  const task = await waitFor(async () => {
    const result = await client.searchUserTasks({
      filter: { processInstanceKey: started.processInstanceKey, elementId: ElementId.assumeExists("ReviewProbe"), state: "CREATED" },
      page: { limit: 10 },
    }, { consistency: { waitUpToMs: 0 } });
    return result.items[0];
  }, "the isolated native user task");
  await client.assignUserTask({ userTaskKey: task.userTaskKey, assignee: config.username });
  await client.completeUserTask({ userTaskKey: task.userTaskKey, variables: { setupProbeReview: "complete" } });
  const completion = await waitFor(async () => {
    try {
      return await readTrustedCompletion(config, {
        processInstanceKey: started.processInstanceKey,
        elementInstanceKey: task.elementInstanceKey,
        userTaskKey: task.userTaskKey,
      });
    } catch (error) {
      if (error instanceof Error && error.message.startsWith("A unique authenticated")) return undefined;
      throw error;
    }
  }, "authenticated completion audit evidence");
  if (handled !== 1 || completion.actorId !== config.username) {
    throw new Error("Probe did not establish one worker execution and the authenticated completing user.");
  }
  console.log(JSON.stringify({
    result: "passed",
    scope: "isolated setup probe; not an A/B business scenario",
    processId,
    processInstanceKey: started.processInstanceKey,
    workerJobsCompleted: handled,
    completion,
    businessAuthorityCheck: "not asserted by identity evidence",
  }, null, 2));
} catch (error) {
  console.error(error instanceof Error ? error.message : "Setup probe failed.");
  process.exitCode = 1;
} finally {
  await worker.stopGracefully({ waitUpToMs: 2000 });
}
