import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import {
  AdapterAction,
  Candidate,
  CostEstimate,
  CostResource,
  Decision,
  DecisionResult,
  DecisionValidationError,
  Outcome,
  OutcomeStatus,
  PolicyContext,
  createDecisionRecord,
  createDecisionRecordAsync,
  recordOutcome,
  recordOutcomeAsync,
} from "../dist/index.js";

const fixture = JSON.parse(
  readFileSync(
    new URL("../../../../schemas/decision/fixtures/valid/allow.json", import.meta.url),
    "utf8",
  ),
);

function sampleInputs() {
  const candidate = new Candidate({
    candidateId: "cand-001",
    predictorName: "synthetic-ranker",
    predictorVersion: "0.1.0",
    resourceCategory: "public_catalog",
    confidence: 0.93,
    estimatedCosts: [
      new CostEstimate({ resource: CostResource.TOKENS, amount: 120, unit: "token" }),
      new CostEstimate({ resource: CostResource.MEMORY, amount: 65536, unit: "byte" }),
    ],
  });
  const policy = new PolicyContext({
    policyId: "default-policy",
    version: "1",
    sha256: "a".repeat(64),
  });
  const decision = new Decision({
    result: DecisionResult.ALLOW,
    reasonCode: "confidence_and_budget_ok",
    matchedRuleIds: ["confidence_minimum", "token_budget"],
  });
  return { candidate, policy, decision };
}

test("serializes the shared allow fixture without language drift", () => {
  const { candidate, policy, decision } = sampleInputs();
  const record = createDecisionRecord(candidate, policy, decision, {
    adapter: new AdapterAction({ name: "fixture-adapter", version: "1.0.0", actionId: "act-001" }),
    outcome: new Outcome({
      status: OutcomeStatus.HIT,
      observedAt: "2026-01-15T10:00:01Z",
      latencyMs: 12.5,
    }),
    clock: () => new Date("2026-01-15T10:00:00Z"),
    idProvider: () => "dec-allow-001",
  });
  assert.deepEqual(JSON.parse(JSON.stringify(record)), fixture);
});

test("injected clock and ID providers make records deterministic", () => {
  const { candidate, policy, decision } = sampleInputs();
  const options = {
    clock: () => new Date("2026-01-15T10:00:00Z"),
    idProvider: () => "decision-001",
    traceId: "trace-001",
  };
  const first = createDecisionRecord(candidate, policy, decision, options);
  const second = createDecisionRecord(candidate, policy, decision, options);
  assert.deepEqual(first, second);
  assert.equal(first.occurredAt, "2026-01-15T10:00:00Z");
});

test("validates confidence, cost units, policy hashes and decision results", () => {
  assert.throws(
    () => new Candidate({
      candidateId: "candidate-1",
      predictorName: "ranker",
      predictorVersion: "1",
      resourceCategory: "public",
      confidence: 1.1,
    }),
    DecisionValidationError,
  );
  assert.throws(
    () => new CostEstimate({ resource: CostResource.MEMORY, amount: 10, unit: "token" }),
    DecisionValidationError,
  );
  assert.throws(
    () => new PolicyContext({ policyId: "policy", version: "1", sha256: "not-a-sha" }),
    DecisionValidationError,
  );
  assert.throws(
    () => new Decision({ result: "execute", reasonCode: "unsafe_action" }),
    DecisionValidationError,
  );
});

test("rejects malformed identifiers, duplicate rule IDs and timestamps without zones", () => {
  assert.throws(
    () => new Candidate({
      candidateId: "bad id",
      predictorName: "ranker",
      predictorVersion: "1",
      resourceCategory: "public",
    }),
    DecisionValidationError,
  );
  assert.throws(
    () => new Decision({ result: "deny", reasonCode: "valid_code", matchedRuleIds: ["same", "same"] }),
    DecisionValidationError,
  );
  assert.throws(
    () => new Outcome({ status: "hit", observedAt: "2026-01-15T10:00:00" }),
    DecisionValidationError,
  );
});

test("outcome attachment is immutable and single-assignment", () => {
  const { candidate, policy, decision } = sampleInputs();
  const record = createDecisionRecord(candidate, policy, decision, {
    clock: () => new Date("2026-01-15T10:00:00Z"),
    idProvider: () => "decision-001",
  });
  const outcome = new Outcome({ status: "miss", observedAt: "2026-01-15T10:00:02Z" });
  const updated = recordOutcome(record, outcome);
  assert.equal(record.outcome, undefined);
  assert.equal(updated.outcome, outcome);
  assert.throws(() => recordOutcome(updated, outcome), DecisionValidationError);
  assert.equal(Object.isFrozen(record), true);
});

test("async entry points preserve the synchronous semantics", async () => {
  const { candidate, policy, decision } = sampleInputs();
  const options = {
    clock: () => new Date("2026-01-15T10:00:00Z"),
    idProvider: () => "decision-001",
  };
  const syncRecord = createDecisionRecord(candidate, policy, decision, options);
  const asyncRecord = await createDecisionRecordAsync(candidate, policy, decision, options);
  assert.deepEqual(JSON.parse(JSON.stringify(syncRecord)), JSON.parse(JSON.stringify(asyncRecord)));
  const outcome = new Outcome({ status: "failed", observedAt: "2026-01-15T10:00:02Z", errorCode: "adapter_timeout" });
  assert.deepEqual(
    JSON.parse(JSON.stringify(recordOutcome(syncRecord, outcome))),
    JSON.parse(JSON.stringify(await recordOutcomeAsync(asyncRecord, outcome))),
  );
});

test("default records contain metadata only", () => {
  const { candidate, policy, decision } = sampleInputs();
  const record = createDecisionRecord(candidate, policy, decision, {
    clock: () => new Date("2026-01-15T10:00:00Z"),
    idProvider: () => "decision-001",
  });
  const serialized = JSON.stringify(record);
  for (const field of ["prompt", "documentText", "embedding", "toolArguments", "headers"]) {
    assert.equal(serialized.includes(field), false);
  }
});
