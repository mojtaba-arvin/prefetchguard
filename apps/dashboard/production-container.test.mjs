import test from "node:test";
import assert from "node:assert/strict";
import { createServer as createHttpServer } from "node:http";
import { createDashboardServer } from "./server.mjs";

async function listen(server) {
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const address = server.address();
  return { url: `http://127.0.0.1:${address.port}`, close: () => new Promise((resolve) => server.close(resolve)) };
}

async function fixture(upstreamHandler, options = {}) {
  const upstream = createHttpServer(upstreamHandler);
  const upstreamAddress = await listen(upstream);
  const dashboard = createDashboardServer({ collectorUrl: upstreamAddress.url, ...options });
  const dashboardAddress = await listen(dashboard);
  return {
    url: dashboardAddress.url,
    close: async () => { await dashboardAddress.close(); await upstreamAddress.close(); },
  };
}

test("serves only allowlisted static assets with safe headers", async () => {
  const f = await fixture((_req, res) => res.end("{}"));
  try {
    const response = await fetch(f.url + "/");
    assert.equal(response.status, 200);
    assert.match(await response.text(), /Decision operations/);
    assert.equal(response.headers.get("x-content-type-options"), "nosniff");
    assert.equal(response.headers.get("x-frame-options"), "DENY");
    assert.equal(response.headers.get("cache-control"), "no-store");
    assert.equal((await fetch(f.url + "/../../etc/passwd")).status, 404);
    assert.equal((await fetch(f.url + "/unknown.js")).status, 404);
  } finally { await f.close(); }
});

test("forwards the browser Authorization header only to GET /v1/events", async () => {
  let authorization;
  const f = await fixture((req, res) => {
    authorization = req.headers.authorization;
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ items: [], total: 0 }));
  });
  try {
    const response = await fetch(f.url + "/v1/events?limit=10", {
      headers: { authorization: "Bearer runtime-only-token" },
    });
    assert.equal(response.status, 200);
    assert.equal(authorization, "Bearer runtime-only-token");
    assert.deepEqual(await response.json(), { items: [], total: 0 });
  } finally { await f.close(); }
});

test("denies writes and every other API path", async () => {
  const f = await fixture((_req, res) => res.end("{}"));
  try {
    assert.equal((await fetch(f.url + "/v1/events", { method: "POST" })).status, 405);
    assert.equal((await fetch(f.url + "/v1/events:batch")).status, 404);
    assert.equal((await fetch(f.url + "/v1/admin")).status, 404);
  } finally { await f.close(); }
});

test("preserves safe upstream errors and maps unavailable collectors to 502", async () => {
  const f = await fixture((_req, res) => {
    res.writeHead(503, { "content-type": "application/json", "set-cookie": "must-not-forward" });
    res.end(JSON.stringify({ detail: { code: "unavailable" } }));
  });
  try {
    const response = await fetch(f.url + "/v1/events");
    assert.equal(response.status, 503);
    assert.equal(response.headers.get("set-cookie"), null);
  } finally { await f.close(); }

  const unavailable = createDashboardServer({ collectorUrl: "http://127.0.0.1:1", timeoutMs: 100 });
  const addr = await listen(unavailable);
  try {
    assert.equal((await fetch(addr.url + "/v1/events")).status, 502);
  } finally { await addr.close(); }
});

test("bounds upstream response size and request duration", async () => {
  const large = await fixture((_req, res) => {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ data: "x".repeat(4096) }));
  }, { maxResponseBytes: 1024 });
  try {
    const response = await fetch(large.url + "/v1/events");
    assert.equal(response.status, 502);
    assert.match(await response.text(), /collector_response_too_large/);
  } finally { await large.close(); }

  const slow = await fixture((_req, res) => {
    setTimeout(() => { if (!res.destroyed) { res.writeHead(200, { "content-type": "application/json" }); res.end("{}"); } }, 100);
  }, { timeoutMs: 10 });
  try {
    const response = await fetch(slow.url + "/v1/events");
    assert.equal(response.status, 502);
    assert.match(await response.text(), /collector_unavailable/);
  } finally { await slow.close(); }
});
