# PrefetchGuard MCP Middleware

Framework-neutral TypeScript middleware for explicitly marked speculative MCP tool calls. The package uses the shared `@prefetchguard/core` decision-record primitives and does not require a live MCP server or vendor SDK.

## Build and test

```sh
cd packages/typescript/prefetchguard-core
npm ci
npm run build

cd ../../adapters/typescript/mcp
npm ci
npm test
```

The adapter imports the built core package from the monorepo. The CI workflow builds core first.

## Integration model

Wrap the MCP tool handler:

```ts
import { createMcpPrefetchMiddleware } from "@prefetchguard/mcp-middleware";
import { Decision, DecisionResult } from "@prefetchguard/core";

const middleware = createMcpPrefetchMiddleware({
  evaluate: async (candidate, policyContext) => {
    // Inject the application's deterministic policy evaluator.
    return new Decision({
      result: DecisionResult.ALLOW,
      reasonCode: "policy_allow",
    });
  },
  timeoutMs: 3000,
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

Only requests explicitly marked with `_meta.prefetchguard.speculative === true` are evaluated. Non-speculative calls pass through unchanged. Candidate and policy context metadata are validated with the shared core classes. The policy evaluator is injected; this adapter does not invent policy semantics.

A deny or defer decision emits a decision record and throws `PolicyBlockedError` without invoking the tool handler. Allowed calls receive an adapter action and one final outcome record. Success is `hit`; returned MCP error results are recorded as `failed/protocol_error`; timeouts, cancellation and thrown errors have distinct outcomes.

## Safety and idempotency

- Raw MCP arguments and tool results are never copied into decision records or the record callback.
- The request fingerprint is a SHA-256 digest held only in a bounded in-memory idempotency cache.
- Concurrent duplicate IDs share one in-flight execution. Reusing a completed ID is rejected; reusing an ID with different request data is rejected.
- The cache is bounded by `maxCacheEntries`; once an old completed entry is evicted, the idempotency window for that ID has expired.
- Timeouts abort the handler signal. Handlers must cooperate with `AbortSignal`; JavaScript cannot forcibly stop a non-cooperative tool implementation.
- Retries default to zero and require `idempotent: true`. Only transient transport codes are retried by default; policy blocks, protocol errors and cancellations are not retried.
- Record callback failures are isolated from the tool result.

This is middleware, not a policy engine, transport server, or guarantee that arbitrary side-effecting tools are safe to retry.
