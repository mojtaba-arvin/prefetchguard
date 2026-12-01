import test from "node:test";
import assert from "node:assert/strict";

import {
  Candidate,
  Decision,
  DecisionResult,
  PolicyContext,
} from "../dist/core/index.js";
import {
  AdapterTimeoutError,
  createMcpPrefetchMiddleware,
  DuplicateRequestIdError,
  MiddlewareConfigurationError,
  PolicyBlockedError,
  PolicyEvaluationTimeoutError,
  RequestCancelledError,
} from "../dist/middleware.js";

function metadata() {
  return {
    speculative: true,
    candidate: new Candidate({
      candidateId: "candidate-mcp-1",
      predictorName: "synthetic-ranker",
      predictorVersion: "1.0.0",
      resourceCategory: "public_catalog",
      confidence: 0.94,
    }),
    policyContext: new PolicyContext({
      policyId: "policy-mcp-1",
      version: "1",
      sha256: "a".repeat(64),
    }),
    traceId: "trace-mcp-1",
    parentDecisionId: "parent-decision-1",
  };
}

function request(id = "request-1", speculative = true, argumentsValue = { query: "private-prompt" }) {
  return {
    id,
    method: "tools/call",
    params: {
      name: "catalog_search",
      arguments: argumentsValue,
      _meta: { prefetchguard: { ...metadata(), speculative } },
    },
  };
}

function decision(result = DecisionResult.ALLOW) {
  return new Decision({
    result,
    reasonCode: result === DecisionResult.ALLOW ? "safe_prefetch" : "policy_denied",
    matchedRuleIds: ["rule-safe"],
  });
}

function fixedOptions(overrides = {}) {
  let id = 0;
  return {
    evaluate: () => decision(),
    clock: () => new Date("2026-01-15T10:00:00.000Z"),
    idProvider: () => `decision-mcp-${++id}`,
    onRecord: () => undefined,
    ...overrides,
  };
}

test("non-speculative MCP calls pass through unchanged", async () => {
  let evaluated = 0;
  const middleware = createMcpPrefetchMiddleware(fixedOptions({
    evaluate: () => {
      evaluated += 1;
      return decision();
    },
  }));
  const req = request("ordinary", false);
  const expected = { content: [{ type: "text", text: "ordinary result" }] };
  const actual = await middleware(req, async (received) => {
    assert.equal(received, req);
    return expected;
  });
  assert.equal(actual, expected);
  assert.equal(evaluated, 0);
});

test("denied speculative calls never reach the tool handler", async () => {
  let called = false;
  const records = [];
  const middleware = createMcpPrefetchMiddleware(fixedOptions({
    evaluate: () => decision(DecisionResult.DENY),
    onRecord: (record) => records.push(record),
  }));
  await assert.rejects(
    middleware(request("denied"), async () => {
      called = true;
      return "must-not-run";
    }),
    PolicyBlockedError,
  );
  assert.equal(called, false);
  assert.equal(records.length, 1);
  assert.equal(records[0].decision.result, DecisionResult.DENY);
  assert.equal(records[0].adapter, undefined);
  assert.equal(records[0].outcome, undefined);
});

test("allowed calls emit a metadata-only record with a hit outcome", async () => {
  const records = [];
  const middleware = createMcpPrefetchMiddleware(fixedOptions({
    onRecord: (record) => records.push(record),
  }));
  const result = await middleware(
    request("allowed"),
    async () => ({ content: [{ type: "text", text: "private-tool-result" }] }),
  );
  assert.equal(result.content[0].text, "private-tool-result");
  assert.equal(records.length, 1);
  assert.equal(records[0].decision.result, DecisionResult.ALLOW);
  assert.equal(records[0].adapter.name, "catalog_search");
  assert.equal(records[0].outcome.status, "hit");
  assert.equal(records[0].traceId, "trace-mcp-1");
  const serialized = JSON.stringify(records[0]);
  assert.equal(serialized.includes("private-prompt"), false);
  assert.equal(serialized.includes("private-tool-result"), false);
  assert.equal(serialized.includes("arguments"), false);
});

test("timeouts become failed outcomes and never silently succeed", async () => {
  const records = [];
  const middleware = createMcpPrefetchMiddleware(fixedOptions({
    timeoutMs: 10,
    onRecord: (record) => records.push(record),
  }));
  await assert.rejects(
    middleware(request("timeout"), () => new Promise((resolve) => setTimeout(resolve, 100))),
    AdapterTimeoutError,
  );
  assert.equal(records[0].outcome.status, "failed");
  assert.equal(records[0].outcome.errorCode, "adapter_timeout");
});

test("external cancellation becomes a cancelled outcome", async () => {
  const records = [];
  const controller = new AbortController();
  const middleware = createMcpPrefetchMiddleware(fixedOptions({
    timeoutMs: 1000,
    onRecord: (record) => records.push(record),
  }));
  const operation = middleware(
    request("cancelled"),
    (_request, context) => new Promise((resolve, reject) => {
      context.signal.addEventListener("abort", () => reject(new Error("aborted")), { once: true });
    }),
    controller.signal,
  );
  setTimeout(() => controller.abort(), 5);
  await assert.rejects(operation, RequestCancelledError);
  assert.equal(records[0].outcome.status, "cancelled");
  assert.equal(records[0].outcome.errorCode, "request_cancelled");
});

test("MCP protocol error results are returned and recorded as failures", async () => {
  const records = [];
  const middleware = createMcpPrefetchMiddleware(fixedOptions({
    onRecord: (record) => records.push(record),
  }));
  const response = { isError: true, content: [{ type: "text", text: "protocol failure" }] };
  const result = await middleware(request("protocol"), async () => response);
  assert.equal(result, response);
  assert.equal(records[0].outcome.status, "failed");
  assert.equal(records[0].outcome.errorCode, "protocol_error");
});

test("retries are bounded and require an explicitly idempotent tool", async () => {
  const records = [];
  let calls = 0;
  const middleware = createMcpPrefetchMiddleware(fixedOptions({
    idempotent: true,
    maxRetries: 1,
    onRecord: (record) => records.push(record),
  }));
  const result = await middleware(request("retry"), async () => {
    calls += 1;
    if (calls === 1) {
      const error = new Error("transient");
      error.code = "ECONNRESET";
      throw error;
    }
    return "recovered";
  });
  assert.equal(result, "recovered");
  assert.equal(calls, 2);
  assert.equal(records.length, 1);
  assert.equal(records[0].outcome.status, "hit");
  assert.throws(
    () => createMcpPrefetchMiddleware(fixedOptions({ maxRetries: 1 })),
    MiddlewareConfigurationError,
  );
});

test("concurrent duplicate IDs share one in-flight execution", async () => {
  let calls = 0;
  let release;
  let markStarted;
  const handlerStarted = new Promise((resolve) => { markStarted = resolve; });
  const middleware = createMcpPrefetchMiddleware(fixedOptions());
  const req = request("duplicate-inflight");
  const handler = () => new Promise((resolve) => {
    calls += 1;
    release = resolve;
    markStarted();
  });
  const first = middleware(req, handler);
  await handlerStarted;
  const firstState = await Promise.race([
    first.then(() => "settled", () => "settled"),
    new Promise((resolve) => setTimeout(() => resolve("pending"), 10)),
  ]);
  assert.equal(firstState, "pending");
  assert.deepEqual(middleware.getIdempotencyStats(), { entries: 1, inFlight: 1, settled: 0 });
  const second = middleware(req, handler).catch((error) => {
    console.log("idempotency debug", error.message, middleware.getIdempotencyStats());
    throw error;
  });
  assert.equal(calls, 1);
  release("same-result");
  const results = await Promise.all([first, second]);
  assert.deepEqual(results, ["same-result", "same-result"]);
});

test("completed duplicate IDs are rejected without re-execution", async () => {
  let calls = 0;
  const middleware = createMcpPrefetchMiddleware(fixedOptions());
  const req = request("duplicate-completed");
  await middleware(req, async () => {
    calls += 1;
    return "once";
  });
  await assert.rejects(
    middleware(req, async () => {
      calls += 1;
      return "twice";
    }),
    DuplicateRequestIdError,
  );
  assert.equal(calls, 1);
});

test("reusing a request ID with different arguments is rejected", async () => {
  const middleware = createMcpPrefetchMiddleware(fixedOptions());
  await middleware(request("mismatch"), async () => "first");
  await assert.rejects(
    middleware(request("mismatch", true, { query: "different" }), async () => "second"),
    DuplicateRequestIdError,
  );
});

test("idempotency cache is bounded and refuses all-in-flight overflow", async () => {
  const middleware = createMcpPrefetchMiddleware(fixedOptions({ maxCacheEntries: 1 }));
  let release;
  const first = middleware(
    request("cache-first"),
    () => new Promise((resolve) => { release = resolve; }),
  );
  await new Promise((resolve) => setTimeout(resolve, 0));
  await assert.rejects(
    middleware(request("cache-second"), async () => "second"),
    MiddlewareConfigurationError,
  );
  release("first");
  await first;
});

test("invalid speculative metadata fails before invoking the handler", async () => {
  const middleware = createMcpPrefetchMiddleware(fixedOptions());
  const req = {
    id: "invalid",
    params: { _meta: { prefetchguard: { speculative: true, candidate: {}, policyContext: {} } } },
  };
  let called = false;
  await assert.rejects(
    middleware(req, async () => {
      called = true;
      return "unexpected";
    }),
  );
  assert.equal(called, false);
});


test("slow telemetry callbacks are bounded and backlog drops are observable", async () => {
  let release;
  let entered = false;
  const middleware = createMcpPrefetchMiddleware(fixedOptions({
    telemetryTimeoutMs: 10,
    onRecord: () => {
      entered = true;
      return new Promise((resolve) => { release = resolve; });
    },
  }));

  const first = await middleware(request("telemetry-first"), async () => "primary-result");
  assert.equal(first, "primary-result");
  assert.equal(entered, true);
  assert.deepEqual(middleware.getTelemetryStats(), { dropped: 0, failed: 0, timedOut: 1 });

  const second = await middleware(request("telemetry-second"), async () => "second-result");
  assert.equal(second, "second-result");
  assert.deepEqual(middleware.getTelemetryStats(), { dropped: 1, failed: 0, timedOut: 1 });

  release();
  await new Promise((resolve) => setTimeout(resolve, 0));
});

test("denied MCP calls remain denied when telemetry callback never resolves", async () => {
  let called = false;
  const middleware = createMcpPrefetchMiddleware(fixedOptions({
    evaluate: () => decision(DecisionResult.DENY),
    telemetryTimeoutMs: 10,
    onRecord: () => new Promise(() => undefined),
  }));

  await assert.rejects(
    middleware(request("denied-with-hung-telemetry"), async () => {
      called = true;
      return "must-not-run";
    }),
    PolicyBlockedError,
  );
  assert.equal(called, false);
  assert.deepEqual(middleware.getTelemetryStats(), { dropped: 0, failed: 0, timedOut: 1 });
});

test("telemetry timeout must be positive and finite", () => {
  assert.throws(
    () => createMcpPrefetchMiddleware(fixedOptions({ telemetryTimeoutMs: 0 })),
    MiddlewareConfigurationError,
  );
  assert.throws(
    () => createMcpPrefetchMiddleware(fixedOptions({ telemetryTimeoutMs: Number.POSITIVE_INFINITY })),
    MiddlewareConfigurationError,
  );
});


test("telemetry sink errors are counted without changing the tool result", async () => {
  const middleware = createMcpPrefetchMiddleware(fixedOptions({
    onRecord: () => {
      throw new Error("collector unavailable");
    },
  }));
  const result = await middleware(request("telemetry-failure"), async () => "tool-result");
  assert.equal(result, "tool-result");
  assert.deepEqual(middleware.getTelemetryStats(), { dropped: 0, failed: 1, timedOut: 0 });
});


test("hung async policy evaluation times out before the handler and retains a bounded slot", async () => {
  let release;
  let handlerCalled = false;
  const middleware = createMcpPrefetchMiddleware(fixedOptions({
    policyTimeoutMs: 10,
    maxConcurrentPolicyEvaluations: 1,
    evaluate: () => new Promise((resolve) => { release = resolve; }),
  }));
  await assert.rejects(
    middleware(request("policy-timeout"), async () => {
      handlerCalled = true;
      return "must-not-run";
    }),
    PolicyEvaluationTimeoutError,
  );
  assert.equal(handlerCalled, false);
  assert.deepEqual(middleware.getPolicyStats(), { inFlight: 1, failed: 0, saturated: 0, timedOut: 1 });
  await assert.rejects(
    middleware(request("policy-saturated"), async () => {
      handlerCalled = true;
      return "must-not-run";
    }),
    MiddlewareConfigurationError,
  );
  assert.equal(handlerCalled, false);
  assert.deepEqual(middleware.getPolicyStats(), { inFlight: 1, failed: 0, saturated: 1, timedOut: 1 });
  release(decision());
  await new Promise((resolve) => setTimeout(resolve, 0));
  assert.equal(middleware.getPolicyStats().inFlight, 0);
});

test("policy evaluator exceptions fail closed and are observable", async () => {
  let handlerCalled = false;
  const middleware = createMcpPrefetchMiddleware(fixedOptions({
    evaluate: () => { throw new Error("policy backend unavailable"); },
  }));
  await assert.rejects(
    middleware(request("policy-error"), async () => {
      handlerCalled = true;
      return "must-not-run";
    }),
    /policy backend unavailable/,
  );
  assert.equal(handlerCalled, false);
  assert.equal(middleware.getPolicyStats().failed, 1);
});

test("policy timeout and concurrency settings are validated", () => {
  assert.throws(
    () => createMcpPrefetchMiddleware(fixedOptions({ policyTimeoutMs: 0 })),
    MiddlewareConfigurationError,
  );
  assert.throws(
    () => createMcpPrefetchMiddleware(fixedOptions({ maxConcurrentPolicyEvaluations: 0 })),
    MiddlewareConfigurationError,
  );
});
