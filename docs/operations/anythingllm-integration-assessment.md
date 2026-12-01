# AnythingLLM retrieval-boundary compatibility assessment

**Status:** Source inspection only; no instance access, integration, or pilot execution.  
**Work item:** [#133](https://github.com/mojtaba-arvin/prefetchguard/issues/133)  
**Parent:** [#109](https://github.com/mojtaba-arvin/prefetchguard/issues/109)

## Source snapshot inspected

- Repository: [Mintplex-Labs/anything-llm](https://github.com/Mintplex-Labs/anything-llm)
- Inspected commit: [`b01447009150507ae0cfd1304e3492fcaf2a92d8`](https://github.com/Mintplex-Labs/anything-llm/commit/b01447009150507ae0cfd1304e3492fcaf2a92d8)
- This is a source snapshot, not evidence that a pilot operator runs this revision.

## Candidate pre-execution boundary

The inspected source has an explicit retrieval call in both the synchronous API chat path and streaming workspace chat path:

- [`server/utils/chats/apiChatHandler.js`](https://github.com/Mintplex-Labs/anything-llm/blob/b01447009150507ae0cfd1304e3492fcaf2a92d8/server/utils/chats/apiChatHandler.js): `chatSync` invokes `VectorDb.performSimilaritySearch(...)` after workspace namespace checks and pinned-document loading, and before source-window filling, context assembly, and LLM completion.
- [`server/utils/chats/stream.js`](https://github.com/Mintplex-Labs/anything-llm/blob/b01447009150507ae0cfd1304e3492fcaf2a92d8/server/utils/chats/stream.js): `streamChat` invokes the same vector search before context assembly and generation.
- [`server/endpoints/chat.js`](https://github.com/Mintplex-Labs/anything-llm/blob/b01447009150507ae0cfd1304e3492fcaf2a92d8/server/endpoints/chat.js): workspace stream-chat routes into `streamChatWithWorkspace`.

This is a plausible hook for governing *speculative prefetch work* only if the pilot can distinguish prefetch candidates from the primary retrieval required to answer the user's current request. A blanket deny of this similarity search would change primary RAG behavior and is not an acceptable PrefetchGuard integration.

## Required integration shape

1. Keep normal user-request retrieval on its existing path and semantics.
2. Identify an actual speculative candidate-generation call site in the operator's exact deployed revision. The inspected `performSimilaritySearch` calls appear to be primary query retrieval; they are not, by themselves, proof of a prefetch hook.
3. Put a small adapter in the AnythingLLM deployment/release overlay (not in PrefetchGuard core). It accepts only minimized candidate metadata and a correlation ID; it must not forward prompts, documents, embeddings, tool arguments/results, secrets, or PII.
4. Ask the PrefetchGuard policy before invoking the speculative retriever callback. Deny/defer must return without calling that callback. The callback invocation counter must be independent of the policy decision log.
5. On timeout, policy/collector error, or adapter unavailability, skip speculative work and preserve the primary request path. Never block or fail the primary request because optional prefetch governance is unavailable.
6. Cover both synchronous and streaming routes, plus any agent/tool retrieval route if the pilot intends to include those modes. Do not claim coverage of agent mode based only on the two non-agent call sites above.

## Verification required before implementation is accepted

- Confirm the exact deployed AnythingLLM commit and identify the specific speculative-prefetch producer; inspect its caller and prove it is not the mandatory primary retrieval.
- Confirm the extension point executes before the speculative callback, not after vector search.
- Test allow, deny, defer, stale candidate, budget exhaustion, timeout, policy failure, collector outage, and cancellation.
- Assert callback count is zero for denied/deferred candidates and primary retrieval still works.
- Verify sanitized decision/audit output contains no sensitive payloads.
- Record patch commit, dependency versions, tests, and rollback procedure.

## Current decision

**Do not implement against the primary `performSimilaritySearch` call as a speculative hook.** Source inspection found a pre-retrieval boundary for primary RAG search, but did not establish a separate speculative-prefetch producer in the inspected snapshot. Proceed only after the exact pilot revision and actual prefetch producer are identified. If the deployed application has no such hook, record incompatibility and stop rather than instrumenting after execution or suppressing primary retrieval.

No external instance was accessed, no operator authorization was inferred, and no integration or runtime behavior is claimed.


## Expanded prefetch keyword audit

A repository-wide GitHub code search for `prefetch` at the pinned source snapshot found the following categories:

- `server/utils/helpers/index.js` — `resolveProviderConnector` calls `ModelRouterService.gatherRoutingContext` for the `anythingllm-router` provider. That context gathers recent chat history, a system prompt, pinned documents, parsed files, and token/message counts before routing. The resulting `prefetchedContext` is reused by the normal chat flow. This is model-routing/context preparation, not a separate speculative retrieval candidate stream.
- `server/utils/router/index.js` — `gatherRoutingContext` performs the above context assembly; it does not call the vector database similarity search or produce speculative retrieval candidates.
- `server/utils/chats/stream.js` and `server/utils/chats/embed.js` — reuse router-provided context when present, then call `VectorDb.performSimilaritySearch` for the current user message. This remains mandatory primary RAG retrieval.
- Remaining keyword matches are frontend document-picker folder prefetch/hover loading and tests/comments; they are not speculative RAG retrieval.

The router context call occurs before model routing and chat completion, but its contents are needed for routing and then become primary conversation context. Governing or denying it would alter mandatory request behavior, not safely suppress optional prefetch.

**Decision for inspected commit:** No distinct speculative RAG prefetch producer or safe PrefetchGuard candidate callback was identified. Do not instrument these primary context/vector retrieval calls. The pinned source snapshot is therefore not currently integrable for the requested speculative-prefetch pilot without an application-side change that introduces an explicit optional-prefetch boundary. The exact operator-deployed revision remains unknown and must be checked only after #130/#131 are complete.
