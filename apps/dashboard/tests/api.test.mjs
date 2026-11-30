import test from "node:test";
import assert from "node:assert/strict";

import { fetchEvents } from "../api.mjs";

test("collector client paginates with a bounded page size", async () => {
  const calls = [];
  const fetchImpl = async (url, options) => {
    calls.push({ url: new URL(url), options });
    const offset = Number(new URL(url).searchParams.get("offset"));
    const items = offset === 0
      ? Array.from({ length: 100 }, (_, index) => ({ eventId: `event-${index}` }))
      : Array.from({ length: 50 }, (_, index) => ({ eventId: `event-${100 + index}` }));
    return {
      ok: true,
      json: async () => ({ items, total: 250 }),
    };
  };
  const result = await fetchEvents({
    baseUrl: "http://127.0.0.1:8080",
    token: "local-secret",
    policyId: "policy-1",
    decisionResult: "allow",
    pageSize: 100,
    maxEvents: 150,
    fetchImpl,
  });
  assert.equal(result.loaded, 150);
  assert.equal(result.total, 250);
  assert.equal(result.partial, true);
  assert.equal(calls.length, 2);
  assert.equal(calls[0].url.searchParams.get("offset"), "0");
  assert.equal(calls[1].url.searchParams.get("offset"), "100");
  assert.equal(calls[0].url.searchParams.get("policy_id"), "policy-1");
  assert.equal(calls[0].options.headers.Authorization, "Bearer local-secret");
});

test("collector client returns a typed error code from API responses", async () => {
  await assert.rejects(
    fetchEvents({
      baseUrl: "http://127.0.0.1:8080",
      token: "bad-token",
      fetchImpl: async () => ({
        ok: false,
        status: 401,
        json: async () => ({ detail: { code: "unauthorized" } }),
      }),
    }),
    /unauthorized/,
  );
});

test("collector client rejects unbounded or invalid pagination settings", async () => {
  await assert.rejects(
    fetchEvents({
      baseUrl: "http://127.0.0.1:8080",
      token: "x",
      pageSize: 1001,
    }),
    /pageSize/,
  );
  await assert.rejects(
    fetchEvents({
      baseUrl: "http://127.0.0.1:8080",
      token: "x",
      maxEvents: 10001,
    }),
    /maxEvents/,
  );
});

test("collector client rejects malformed API pages", async () => {
  await assert.rejects(
    fetchEvents({
      baseUrl: "http://127.0.0.1:8080",
      token: "x",
      fetchImpl: async () => ({
        ok: true,
        json: async () => ({ items: "not-an-array", total: 1 }),
      }),
    }),
    /invalid_collector_response/,
  );
});
