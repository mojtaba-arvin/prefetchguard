/** Bounded collector API client. Tokens are passed per call and never persisted. */

export async function fetchEvents({
  baseUrl,
  token,
  policyId = "",
  decisionResult = "",
  pageSize = 100,
  maxEvents = 1000,
  fetchImpl = fetch,
}) {
  if (!Number.isInteger(pageSize) || pageSize < 1 || pageSize > 1000) {
    throw new TypeError("pageSize must be between 1 and 1000");
  }
  if (!Number.isInteger(maxEvents) || maxEvents < 1 || maxEvents > 10000) {
    throw new TypeError("maxEvents must be between 1 and 10000");
  }
  const root = new URL(baseUrl);
  const items = [];
  let total = 0;
  while (items.length < maxEvents) {
    const limit = Math.min(pageSize, maxEvents - items.length);
    const url = new URL("/v1/events", root);
    url.searchParams.set("limit", String(limit));
    url.searchParams.set("offset", String(items.length));
    if (policyId) url.searchParams.set("policy_id", policyId);
    if (decisionResult) url.searchParams.set("decision_result", decisionResult);
    const response = await fetchImpl(url, {
      method: "GET",
      headers: { Authorization: `Bearer ${token}`, Accept: "application/json" },
    });
    if (!response.ok) {
      let code = `http_${response.status}`;
      try {
        code = (await response.json())?.detail?.code || code;
      } catch {
        // Keep the stable status-based error code.
      }
      throw new Error(code);
    }
    const page = await response.json();
    if (!Array.isArray(page.items) || !Number.isInteger(page.total)) {
      throw new Error("invalid_collector_response");
    }
    total = page.total;
    items.push(...page.items);
    if (page.items.length === 0 || items.length >= total) break;
  }
  return { items, total, loaded: items.length, partial: items.length < total };
}
