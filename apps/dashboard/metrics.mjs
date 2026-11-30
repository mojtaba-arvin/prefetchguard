/** Pure summary formulas over the records currently loaded in the dashboard. */

function percentile(values, fraction) {
  if (values.length === 0) return null;
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.max(0, Math.ceil(fraction * sorted.length) - 1)];
}

export function computeSummary(items) {
  const records = items
    .map((item) => item?.decisionRecord)
    .filter((record) => record && record.decision && record.candidate);
  const counts = { allow: 0, deny: 0, defer: 0 };
  const outcomes = { hit: 0, miss: 0, unused: 0, failed: 0, cancelled: 0, unknown: 0, missing: 0 };
  const latencies = [];
  const times = [];
  for (const record of records) {
    if (Object.hasOwn(counts, record.decision.result)) counts[record.decision.result] += 1;
    const occurred = Date.parse(record.occurredAt);
    if (Number.isFinite(occurred)) times.push(occurred);
    const outcome = record.outcome;
    if (!outcome || !Object.hasOwn(outcomes, outcome.status)) {
      outcomes.missing += 1;
    } else {
      outcomes[outcome.status] += 1;
      if (Number.isFinite(outcome.latencyMs) && outcome.latencyMs >= 0) {
        latencies.push(outcome.latencyMs);
      }
    }
  }
  const total = records.length;
  const hitMiss = outcomes.hit + outcomes.miss;
  const usedPrefetch = hitMiss + outcomes.unused;
  const groundTruthLabels = items.filter(
    (item) => typeof item?.groundTruthPrefetchUseful === "boolean",
  );
  let tp = 0;
  let fp = 0;
  let fn = 0;
  for (const item of groundTruthLabels) {
    const allow = item.decisionRecord?.decision?.result === "allow";
    if (allow && item.groundTruthPrefetchUseful) tp += 1;
    else if (allow) fp += 1;
    else if (item.groundTruthPrefetchUseful) fn += 1;
  }
  return {
    decisionCount: total,
    deniedCount: counts.deny,
    denialRate: total ? counts.deny / total : null,
    outcomes,
    cacheHitRate: hitMiss ? outcomes.hit / hitMiss : null,
    unusedPrefetchRate: usedPrefetch ? outcomes.unused / usedPrefetch : null,
    latencyP95Ms: percentile(latencies, 0.95),
    latencySampleCount: latencies.length,
    precision: tp + fp ? tp / (tp + fp) : null,
    recall: tp + fn ? tp / (tp + fn) : null,
    groundTruthSampleCount: groundTruthLabels.length,
    windowStart: times.length ? new Date(Math.min(...times)).toISOString() : null,
    windowEnd: times.length ? new Date(Math.max(...times)).toISOString() : null,
  };
}

export function formatPercent(value) {
  return value === null || !Number.isFinite(value) ? "Unavailable" : `${(value * 100).toFixed(1)}%`;
}

export function formatLatency(value) {
  return value === null || !Number.isFinite(value) ? "Unavailable" : `${value.toFixed(1)} ms`;
}
