import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import {
  AdapterAction,
  Candidate,
  CostEstimate,
  Decision,
  DecisionResult,
  Outcome,
  OutcomeStatus,
  PolicyContext,
  createDecisionRecord,
} from "../../packages/typescript/prefetchguard-core/dist/index.js";

const expected = JSON.parse(
  await readFile(new URL("./decision-record-golden.json", import.meta.url), "utf8"),
);
const candidate = new Candidate({
  candidateId: "candidate-42",
  predictorName: "catalog-prefetcher",
  predictorVersion: "1.0.0",
  resourceCategory: "public_catalog",
  confidence: 0.93,
  estimatedCosts: [
    new CostEstimate({ resource: "tokens", amount: 3, unit: "token" }),
    new CostEstimate({ resource: "network", amount: 512, unit: "byte" }),
  ],
});
const policyContext = new PolicyContext({
  policyId: "default",
  version: "1.0.0",
  sha256: "a".repeat(64),
});
const decision = new Decision({
  result: DecisionResult.ALLOW,
  reasonCode: "policy_allow",
  matchedRuleIds: ["allow-public-catalog"],
});
const record = createDecisionRecord(candidate, policyContext, decision, {
  adapter: new AdapterAction({
    name: "langchain-retriever",
    version: "0.3.0",
    actionId: "adapter-action-42",
  }),
  outcome: new Outcome({
    status: OutcomeStatus.HIT,
    observedAt: "2026-11-30T12:00:00Z",
    latencyMs: 12.5,
  }),
  traceId: "trace-42",
  occurredAt: "2026-11-30T12:00:00Z",
  idProvider: () => "decision-42",
});
assert.deepEqual(JSON.parse(JSON.stringify(record)), expected);
console.log("TypeScript SDK matches shared golden fixture");
