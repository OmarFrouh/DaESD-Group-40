import { isAbsolute, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import createCamundaClient from "@camunda8/orchestration-cluster-api";

export const PROJECT_ROOT = fileURLToPath(new URL("../../../", import.meta.url));
export const B_MODEL_PATH = "../models/operational-b.bpmn";
export const B_FORM_DIRECTORY = "b/forms";
export const B_FORM_FILES = [
  "BRFN_B_PrepareCommunication.form",
  "BRFN_B_FollowUpContact.form",
  "BRFN_B_AuthorisedReview.form",
] as const;

export interface LocalConfig {
  restAddress: string;
  databasePath: string;
  authStrategy: "BASIC";
  username: string;
  password: string;
}

export function readConfig(env: NodeJS.ProcessEnv = process.env): LocalConfig {
  const endpoint = new URL(env.CAMUNDA_REST_ADDRESS ?? "http://127.0.0.1:8080/v2");
  if (!['http:', 'https:'].includes(endpoint.protocol) ||
      !['127.0.0.1', 'localhost', '[::1]'].includes(endpoint.hostname) ||
      endpoint.username || endpoint.password || endpoint.search || endpoint.hash) {
    throw new Error("This setup targets a loopback Camunda endpoint without inline credentials or query parameters.");
  }
  if (env.CAMUNDA_AUTH_STRATEGY && env.CAMUNDA_AUTH_STRATEGY !== "BASIC") {
    throw new Error("The local setup requires BASIC authentication for attributable task completion.");
  }
  const database = env.BRFN_DB_PATH ?? "./.local/data/brfn-demo.sqlite";
  if (!database.trim()) throw new Error("BRFN_DB_PATH must not be blank.");
  const username = env.CAMUNDA_BASIC_AUTH_USERNAME ?? "demo";
  const password = env.CAMUNDA_BASIC_AUTH_PASSWORD ?? "demo";
  if (!username.trim() || !password) throw new Error("Local Basic credentials must not be blank.");
  return {
    restAddress: endpoint.toString().replace(/\/$/, ""),
    databasePath: isAbsolute(database) ? resolve(database) : resolve(PROJECT_ROOT, database),
    authStrategy: "BASIC",
    username,
    password,
  };
}

export function createClient(config: LocalConfig) {
  return createCamundaClient({
    config: {
      CAMUNDA_REST_ADDRESS: config.restAddress,
      CAMUNDA_AUTH_STRATEGY: config.authStrategy,
      CAMUNDA_BASIC_AUTH_USERNAME: config.username,
      CAMUNDA_BASIC_AUTH_PASSWORD: config.password,
      CAMUNDA_SDK_VALIDATION: "strict",
      CAMUNDA_SDK_HTTP_RETRY_MAX_ATTEMPTS: 1,
    },
    fetch: (input, init) => {
      const timeout = AbortSignal.timeout(10_000);
      const signal = init?.signal ? AbortSignal.any([init.signal, timeout]) : timeout;
      return fetch(input, { ...init, signal });
    },
  });
}
