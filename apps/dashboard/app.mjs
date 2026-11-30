import { fetchEvents } from "./api.mjs";
import { computeSummary, formatLatency, formatPercent } from "./metrics.mjs";

const byId = (id) => document.getElementById(id);
const connectionForm = byId("connection-form");
const filterForm = byId("filter-form");
const apiUrl = byId("api-url");
const apiToken = byId("api-token");
const decisionResult = byId("decision-result");
const policyId = byId("policy-id");
const status = byId("status");
const error = byId("error");
const rows = byId("decision-rows");
const details = byId("detail-fields");
const detailEmpty = byId("detail-empty");
const loadMoreButton = byId("load-more");
const metricsWindow = byId("metrics-window");
const sampleLabel = byId("sample-label");
let loadedItems = [];
let totalAvailable = 0;
let selectedItem = null;
let busy = false;

apiUrl.value = window.location.origin;

function setStatus(message) {
  status.textContent = message;
}

function setError(message) {
  error.textContent = message;
  error.hidden = !message;
}

function addMetric(container, title, value, note) {
  const card = document.createElement("article");
  card.className = "metric-card";
  const heading = document.createElement("h3");
  heading.textContent = title;
  const figure = document.createElement("p");
  figure.textContent = value;
  const caption = document.createElement("small");
  caption.textContent = note;
  card.append(heading, figure, caption);
  container.append(card);
}

function renderMetrics() {
  const summary = computeSummary(loadedItems);
  const container = byId("metrics");
  container.replaceChildren();
  addMetric(container, "Decision count", String(summary.decisionCount), "Unique loaded decision records");
  addMetric(
    container,
    "Denial rate",
    formatPercent(summary.denialRate),
    `${summary.deniedCount} denied / ${summary.decisionCount} decisions`,
  );
  addMetric(
    container,
    "Cache hit rate",
    formatPercent(summary.cacheHitRate),
    `${summary.outcomes.hit} hits / ${summary.outcomes.hit + summary.outcomes.miss} hits and misses`,
  );
  addMetric(
    container,
    "Unused prefetch",
    formatPercent(summary.unusedPrefetchRate),
    `${summary.outcomes.unused} unused / ${summary.outcomes.hit + summary.outcomes.miss + summary.outcomes.unused} observed cache outcomes`,
  );
  addMetric(
    container,
    "Latency p95",
    formatLatency(summary.latencyP95Ms),
    `${summary.latencySampleCount} outcomes with observed latency`,
  );
  const groundTruthNote = summary.groundTruthSampleCount
    ? `${summary.groundTruthSampleCount} ground-truth labels`
    : "Unavailable: collector contract has no ground-truth label";
  const precision = summary.precision === null ? "Unavailable" : formatPercent(summary.precision);
  const recall = summary.recall === null ? "Unavailable" : formatPercent(summary.recall);
  addMetric(container, "Precision / recall", `${precision} / ${recall}`, groundTruthNote);

  if (summary.windowStart && summary.windowEnd) {
    metricsWindow.textContent = `Decision window: ${summary.windowStart} — ${summary.windowEnd} (inclusive endpoints in sample)`;
  } else {
    metricsWindow.textContent = "Decision window: unavailable (no valid occurredAt values)";
  }
  sampleLabel.textContent = `Sample: ${loadedItems.length} / ${totalAvailable}`;
}

function formatTime(value) {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? "Unknown time" : date.toLocaleString();
}

function addCell(row, value) {
  const cell = document.createElement("td");
  cell.textContent = value ?? "—";
  row.append(cell);
  return cell;
}

function renderRows() {
  rows.replaceChildren();
  if (loadedItems.length === 0) {
    const row = document.createElement("tr");
    const cell = addCell(row, "No matching decisions.");
    cell.colSpan = 5;
    cell.className = "empty";
    rows.append(row);
    return;
  }
  for (const item of loadedItems) {
    const record = item.decisionRecord;
    const row = document.createElement("tr");
    const idCell = document.createElement("td");
    const select = document.createElement("button");
    select.type = "button";
    select.textContent = record.decisionId;
    select.setAttribute("aria-label", `Inspect decision ${record.decisionId}`);
    select.addEventListener("click", () => renderDetail(item));
    idCell.append(select);
    row.append(idCell);
    addCell(row, formatTime(record.occurredAt));
    const resultCell = addCell(row, "");
    const badge = document.createElement("span");
    badge.className = `result ${record.decision.result}`;
    badge.textContent = record.decision.result;
    resultCell.append(badge);
    addCell(row, record.decision.reasonCode);
    addCell(row, record.outcome?.status || "Not observed");
    rows.append(row);
  }
}

function detailField(label, value) {
  const term = document.createElement("dt");
  term.textContent = label;
  const description = document.createElement("dd");
  description.textContent = value === undefined || value === null || value === ""
    ? "Not provided"
    : typeof value === "string" ? value : JSON.stringify(value);
  details.append(term, description);
}

function renderDetail(item) {
  selectedItem = item;
  const record = item.decisionRecord;
  details.replaceChildren();
  detailEmpty.hidden = true;
  details.hidden = false;
  detailField("Decision ID", record.decisionId);
  detailField("Occurred at", record.occurredAt);
  detailField("Result", record.decision.result);
  detailField("Reason code", record.decision.reasonCode);
  detailField("Matched rules", record.decision.matchedRuleIds);
  detailField("Policy ID", record.policyContext.policyId);
  detailField("Policy version", record.policyContext.version);
  detailField("Policy SHA-256", record.policyContext.sha256);
  detailField("Resource category", record.candidate.resourceCategory);
  detailField("Confidence", record.candidate.confidence);
  detailField("Estimated costs", record.candidate.estimatedCosts);
  detailField("Adapter", record.adapter);
  detailField("Outcome", record.outcome);
  detailField("Trace ID", record.traceId);
  detailField("Parent decision", record.parentDecisionId);
  detailField("Measured cost", "Not present in the decision record");
}

async function loadRecords(maxEvents = 100) {
  if (busy) return;
  busy = true;
  loadMoreButton.disabled = true;
  setError("");
  setStatus("Loading decision records…");
  try {
    const response = await fetchEvents({
      baseUrl: apiUrl.value.trim(),
      token: apiToken.value,
      policyId: policyId.value.trim(),
      decisionResult: decisionResult.value,
      pageSize: 100,
      maxEvents,
    });
    loadedItems = response.items;
    totalAvailable = response.total;
    if (selectedItem) {
      const replacement = loadedItems.find(
        (item) => item.decisionRecord.decisionId === selectedItem.decisionRecord.decisionId,
      );
      if (replacement) renderDetail(replacement);
      else {
        selectedItem = null;
        details.hidden = true;
        detailEmpty.hidden = false;
      }
    }
    renderRows();
    renderMetrics();
    setStatus(
      response.partial
        ? `Loaded ${response.loaded} records; collector reports ${response.total}. The sample is capped at 1,000.`
        : `Loaded ${response.loaded} of ${response.total} matching records.`,
    );
    loadMoreButton.disabled = !response.partial || response.loaded >= 1000;
    loadMoreButton.textContent = `Load more (${response.loaded}/1000)`;
  } catch (cause) {
    loadedItems = [];
    totalAvailable = 0;
    renderRows();
    renderMetrics();
    setError(`Unable to load collector data: ${cause.message}. Check the URL, token and collector readiness.`);
    setStatus("Collector request failed.");
    loadMoreButton.disabled = true;
  } finally {
    busy = false;
  }
}

connectionForm.addEventListener("submit", (event) => {
  event.preventDefault();
  selectedItem = null;
  details.hidden = true;
  detailEmpty.hidden = false;
  loadRecords(100);
});

filterForm.addEventListener("submit", (event) => {
  event.preventDefault();
  selectedItem = null;
  details.hidden = true;
  detailEmpty.hidden = false;
  loadRecords(100);
});

loadMoreButton.addEventListener("click", () => {
  loadRecords(Math.min(loadedItems.length + 100, 1000));
});
