# PrefetchGuard MCP Middleware

Framework-neutral TypeScript middleware for explicitly marked speculative MCP tool calls. The published package bundles the shared `@prefetchguard/core` runtime and declarations under its `./core` export. Consumers install one tarball; no monorepo-relative import or separate core package installation is required.

## Build and test

```sh
cd packages/adapters/typescript/mcp
npm ci
npm test
```

The build script compiles the shared core sources, compiles the middleware, and stages the core runtime and type declarations inside `dist/core`. The package-install test packs the middleware and installs it into a clean temporary npm project with network access disabled.

## Integration model

Wrap the MCP tool handler:

```ts
import { createMcpPrefetchMiddleware } from "@prefetchguard/mcp-middleware";
import { Decision, DecisionResult } from "@prefetchguard/mcp-middleware/core";

const middleware = createMcpPrefetchMiddleware({
  evaluate: async (candidate, policyContext) => {
    // Inject the application's deterministic policy evaluator.
    return new Decision({
      result: DecisionResult.ALLOW,
      reasonCode: "policy_allow",
    });
  },
  timeoutMs: 3000,
  telemetryTimeoutMs: 100,
  maxRetries: 1,
  idempotent: true, // only when the underlying tool is truly idempotent
  onRecord: async (record) => {
    // Forward metadata-only DecisionRecord to the application's sink.
  },
});

const result = await middleware(mcpRequest, (request, { signal }) =>
  mcpToolHandler(request, { signal }),
);
```

Only requests explicitly marked with `_meta.prefetchguard.speculative === true` are evaluated. Non-speculative calls pass through unchanged. Candidate and policy context metadata are validated with the bundled core classes. The policy evaluator is injected; this adapter does not invent policy semantics.

A deny or defer decision emits a decision record and throws `PolicyBlockedError` without invoking the tool handler. Allowed calls receive an adapter action and one final outcome record. Success is `hit`; returned MCP error results are recorded as `failed/protocol_error`; timeouts, cancellation and thrown errors have distinct outcomes.

## Telemetry isolation

The `onRecord` sink is best-effort and cannot hold the governed tool result indefinitely. `telemetryTimeoutMs` defaults to 100 ms. At most one telemetry callback is in flight per middleware instance; if it is still pending, subsequent records are dropped rather than queued without bound. A callback that times out may complete later. This is not durable delivery or an at-least-once guarantee.

Inspect `middleware.getTelemetryStats()` for monotonic `dropped`, `failed`, and `timedOut` counters. Callback failure, timeout, or saturation never changes the already-made allow/deny decision or the tool result. Prefer a lightweight callback that enqueues into an application-owned bounded exporter.

## Safety and idempotency

- Raw MCP arguments and tool results are never copied into decision records or the record callback.
- The request fingerprint is a SHA-256 digest held only in a bounded in-memory idempotency cache.
- Concurrent duplicate IDs share one in-flight execution. Reusing a completed ID is rejected; reusing an ID with different request data is rejected.
- The cache is bounded by `maxCacheEntries`; once an old completed entry is evicted, the idempotency window for that ID has expired.
- Timeouts abort the handler signal. Handlers must cooperate with `AbortSignal`; JavaScript cannot forcibly stop a non-cooperative tool implementation.
- Retries default to zero and require `idempotent: true`. Only transient transport codes are retried by default; policy blocks, protocol errors and cancellations are not retried.
- Record callback failures are isolated from the tool result.

This is middleware, not a policy engine, transport server, or guarantee that arbitrary side-effecting tools are safe to retry. The core runtime is bundled for standalone distribution; its source remains shared with the monorepo core package.


## Policy evaluator isolation

Promise-based policy evaluation is bounded separately from tool execution and telemetry. `policyTimeoutMs` defaults to 1,000 ms; unresolved evaluations are limited by `maxConcurrentPolicyEvaluations` (default 128). A timed-out Promise keeps its in-flight slot until it settles, so repeated never-resolving evaluators cannot create unbounded work. Timeout, rejection, malformed decisions, and capacity saturation all fail closed before the tool handler. Inspect `middleware.getPolicyStats()` for `inFlight`, `failed`, `saturated`, and `timedOut`. Synchronous JavaScript evaluators must be non-blocking: JavaScript cannot preempt a synchronous function that blocks the event loop.
