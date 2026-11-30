import assert from "node:assert/strict";
import { readFile, writeFile } from "node:fs/promises";

import { fetchEvents } from "../../apps/dashboard/api.mjs";
import { computeSummary } from "../../apps/dashboard/metrics.mjs";

const collectorPath = process.argv[2] ?? "/tmp/prefetchguard-synthetic-erp-collector-events.json";
const metricsPath = process.argv[3] ?? "/tmp/prefetchguard-synthetic-erp-metrics.json";
const summaryPath = process.argv[4] ?? "/tmp/prefetchguard-synthetic-erp-dashboard-summary.json";
const collector = JSON.parse(await readFile(collectorPath, "utf8"));
const metrics = JSON.parse(await readFile(metricsPath, "utf8"));
const storedItems = collector.items;
assert.ok(Array.isArray(storedItems));

let requests = 0;
const fetchImpl = async (url, options) => {
  requests += 1;
  assert.equal(options.headers.Authorization, "Bearer synthetic-token");
  const parsed = new URL(url);
  assert.equal(parsed.pathname, "/v1/events");
  const limit = Number(parsed.searchParams.get("limit"));
  const offset = Number(parsed.searchParams.get("offset"));
  return {
    ok: true,
    json: async () => ({ items: storedItems.slice(offset, offset + limit), total: storedItems.length }),
  };
};

const page = await fetchEvents({
  baseUrl: "http://127.0.0.1:8000",
  token: "synthetic-token",
  pageSize: 5,
  maxEvents: 100,
  fetchImpl,
});
assert.equal(page.loaded, 18);
assert.equal(page.total, 18);
assert.equal(page.partial, false);
assert.equal(requests, 4, "dashboard client must paginate the collector's actual event set");

const summary = computeSummary(page.items);
assert.equal(summary.decisionCount, 18);
assert.equal(summary.deniedCount, 8);
assert.equal(summary.denialRate, 8 / 18);
assert.equal(summary.outcomes.missing, 8);
assert.ok(summary.latencySampleCount > 0);
assert.notEqual(summary.cacheHitRate, null);
assert.notEqual(summary.unusedPrefetchRate, null);
assert.equal(summary.groundTruthSampleCount, 0);
assert.equal(summary.precision, null);
assert.equal(summary.recall, null);
assert.notEqual(summary.windowStart, null);
assert.notEqual(summary.windowEnd, null);

assert.equal(metrics.decisionCount, 9, "metrics package aggregates the Python adapter sample only");
assert.equal(metrics.groundTruth.sampleCount, 9);
assert.notEqual(metrics.groundTruth.precision, null);
assert.notEqual(metrics.groundTruth.recall, null);
assert.equal(summary.precision, null, "dashboard must not invent unavailable ground-truth labels");

await writeFile(summaryPath, JSON.stringify(summary, null, 2) + "\n", "utf8");
console.log(JSON.stringify({ decisions: summary.decisionCount, denied: summary.deniedCount, loaded: page.loaded, dashboardGroundTruth: "unavailable", valid: true }));
