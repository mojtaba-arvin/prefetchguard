import test from "node:test";
import assert from "node:assert/strict";

import { computeSummary, formatLatency, formatPercent } from "../metrics.mjs";

function item(id, result, outcome, extra = {}) {
  return {
    eventId: `event-${id}`,
    ...extra,
    decisionRecord: {
      decisionId: id,
      occurredAt: `2026-01-15T10:00:0${id}Z`,
      candidate: { resourceCategory: "public_catalog" },
      decision: { result, reasonCode: "policy_result" },
      ...(outcome ? { outcome } : {}),
    },
  };
}

test("summary uses explicit denominators and observed outcome latency", () => {
  const summary = computeSummary([
    item("1", "allow", { status: "hit", latencyMs: 10 }),
    item("2", "allow", { status: "miss", latencyMs: 20 }),
    item("3", "deny", { status: "hit", latencyMs: 30 }),
    item("4", "allow", { status: "unused" }),
    item("5", "defer", null),
  ]);
  assert.equal(summary.decisionCount, 5);
  assert.equal(summary.denialRate, 0.2);
  assert.equal(summary.cacheHitRate, 2 / 3);
  assert.equal(summary.unusedPrefetchRate, 0.25);
  assert.equal(summary.latencyP95Ms, 30);
  assert.equal(summary.latencySampleCount, 3);
  assert.equal(summary.outcomes.missing, 1);
});

test("zero denominators and missing latency are unavailable", () => {
  const summary = computeSummary([item("1", "deny", null)]);
  assert.equal(summary.cacheHitRate, null);
  assert.equal(summary.unusedPrefetchRate, null);
  assert.equal(summary.latencyP95Ms, null);
  assert.equal(summary.denialRate, 1);
});

test("precision and recall are computed only when labels are present", () => {
  const summary = computeSummary([
    item("1", "allow", { status: "hit" }, { groundTruthPrefetchUseful: true }),
    item("2", "allow", { status: "miss" }, { groundTruthPrefetchUseful: false }),
    item("3", "deny", null, { groundTruthPrefetchUseful: true }),
    item("4", "allow", { status: "hit" }),
  ]);
  assert.equal(summary.groundTruthSampleCount, 3);
  assert.equal(summary.precision, 0.5);
  assert.equal(summary.recall, 0.5);
});

test("percent and latency formatting preserves unavailable values", () => {
  assert.equal(formatPercent(null), "Unavailable");
  assert.equal(formatPercent(0.5), "50.0%");
  assert.equal(formatLatency(null), "Unavailable");
  assert.equal(formatLatency(12.5), "12.5 ms");
});
