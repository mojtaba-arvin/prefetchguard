# RAG and retrieval framework integration assessment

**Research issue:** [#415](https://github.com/mojtaba-arvin/prefetchguard/issues/415)  
**Parent strategy:** [#414](https://github.com/mojtaba-arvin/prefetchguard/issues/414)  
**Evidence reviewed:** 2026-12-14

## Decision summary

None of the four projects documents a native predictive-prefetch engine that PrefetchGuard can simply attach to. The viable integration pattern is an **explicitly marked speculative branch** with a supported pre-execution boundary. Ordinary retrieval must remain unchanged.

| Project | Status | Candidate/resource | Supported enforcement boundary | Decision |
|---|---|---|---|---|
| LlamaIndex | Existing and verified in this repository | Caller-supplied speculative document/chunk retrieval | Explicit wrapper around a `BaseRetriever` call; sync and async delegation | **Feasible; implemented** in PR #435, tested only against `llama-index-core==0.14.26` |
| Haystack | Existing and verified in this repository | Caller-supplied speculative document retrieval in an explicitly connected pipeline branch | Optional custom component with sync `run()` and async `run_async()`; deny/defer and evaluation failures block before delegate; mandatory sibling branch remains independent | **Implemented** in PR #439; exact `haystack-ai==3.6.0`, Python `>=3.11`; no wider compatibility claim |
| Dify | Candidate; external-service boundary only | Query/chunk retrieval through an external knowledge base | Dify's documented External Knowledge API calls a user-owned retrieval endpoint | **Defer** a Dify-specific adapter. This does not intercept Dify's built-in Knowledge Retrieval node; a self-hosted service would own the retrieval operation |
| RAGFlow | No safe/supported hook found for native retrieval | Dataset/chunk retrieval in the built-in Retrieval component | Workflow nodes and tools can call a separate retrieval service, but no documented hook wraps the built-in Retrieval component before its internal operation | **No-go** for a native adapter; reassess only if a supported extension point is documented |

No candidate should be described as providing predictive prefetch merely because it supports retrieval, async execution, caching, or query expansion. PrefetchGuard governs a caller-marked speculative operation; it does not generate predictions.

## Evaluation method

Scores use a 1–5 scale. Higher is better in every column; for maintenance cost, 5 means low expected burden and 1 means high burden.

| Criterion | Weight | Interpretation |
|---|---:|---|
| Pre-execution enforcement | 35% | A supported boundary can deny/defer before the underlying retrieval executes |
| Product fit | 25% | The host exposes a meaningful optional retrieval/document/chunk operation |
| Ecosystem reach | 15% | Likely value to self-hosted and framework users |
| Outcome/evidence quality | 15% | Safe way to correlate invocation, result, and later usefulness without payload capture |
| Maintenance cost | 10% | Stability, packaging, version churn, and ability to test locally |

The enforcement score is deliberately the largest. Popularity cannot compensate for a post-execution callback or an interception point that cannot prevent the underlying operation.

| Rank | Project | Product fit | Pre-execution | Reach | Outcome/evidence | Maintenance | Weighted score |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | LlamaIndex | 5 | 5 | 4 | 5 | 4 | **4.75** |
| 2 | Haystack | 4 | 5 | 3 | 4 | 3 | **4.10** |
| 3 | Dify (external KB only) | 4 | 3 | 4 | 3 | 2 | **3.30** |
| 4 | RAGFlow (native retrieval) | 4 | 2 | 3 | 3 | 2 | **2.80** |

These are prioritization scores, not benchmark measurements. Dify's score applies only to a separately operated external-knowledge endpoint, not to the built-in retrieval node. RAGFlow's score does not justify a native adapter.

## Project findings

### LlamaIndex — feasible and implemented

**Resource and candidate source.** LlamaIndex exposes document retrieval through `BaseRetriever`. The host does not need to predict a prefetch candidate for PrefetchGuard: the caller supplies the candidate and policy context for an explicitly speculative operation.

**Enforcement.** The documented `retrieve()` and `aretrieve()` entry points delegate to the protected `_retrieve()` and `_aretrieve()` implementation methods. Instrumentation and callback events are useful for tracing but occur as part of retrieval and are not, by themselves, a deny-before-execution control. The merged adapter therefore uses an explicit wrapper and does not monkey-patch the global dispatcher or intercept ordinary queries.

**Evidence.** PR #435 is merged at `4eaf4aaf96904b9d546ce9a506598e1fcc5ad906`. CI on its exact head passed Ruff 0.14.6, the sync/async contract suite, optional package wheel build, cross-language acceptance, and the fail-closed required aggregate. The tested host is exactly `llama-index-core==0.14.26`; no wider compatibility range is claimed.

**Outcome and privacy.** The adapter can record allow/deny and the operation's hit/miss/failed/unknown outcome. A successful retrieval is not evidence that downstream application logic used the returned nodes or that the prefetch was useful. Records remain metadata-only; query strings, node text, embeddings, and document metadata are not exported.

**License:** The repository-root license is MIT; verify the exact package release and transitive dependencies before distribution.

**Primary sources:** [BaseRetriever API](https://developers.llamaindex.ai/python/framework-api-reference/retrievers/), [retriever guide](https://developers.llamaindex.ai/python/framework/module_guides/querying/retriever/), [instrumentation](https://developers.llamaindex.ai/python/framework/module_guides/observability/instrumentation/), [0.14.26 package release](https://pypi.org/project/llama-index-core/0.14.26/), [license](https://github.com/run-llama/llama_index/blob/main/LICENSE).

### Haystack — implemented through an explicitly wired component

**Resource and candidate source.** Haystack retrievers return Documents from a Document Store. The framework documentation describes components as independently callable units with typed inputs and outputs, and pipelines as explicitly connected directed graphs. It does not establish a native predictive-prefetch candidate generator. The speculative candidate must therefore come from an upstream component or the application.

**Enforcement.** A custom component can accept a PrefetchGuard candidate/context, evaluate policy, and call the delegated retriever only on allow. The pipeline author must deliberately connect the speculative branch through that component. A mandatory retrieval branch must not be wrapped or suppressed. This is a supported composition boundary, not a global interceptor.

**Async and failure semantics.** The implementation supports sync `run()` and async `run_async()` for the selected `haystack-ai==3.6.0` target. Tests cover async evaluator and retriever failures, timeout, cancellation, concurrent components, and a synchronous delegate running in a worker thread. Haystack cannot forcibly interrupt a synchronous component already running in a worker thread; cancellation is recorded but the side effect may finish. No broader host-version compatibility is claimed.

**Outcome and privacy.** A component can observe whether its delegate returned Documents or raised an error. It cannot infer whether downstream components used those Documents. Correlation must use opaque IDs and metadata-only records; do not export query text, document content, embeddings, or metadata payloads.

**Implementation.** [PR #439](https://github.com/mojtaba-arvin/prefetchguard/pull/439) implements the optional package and synthetic pipeline contract. CI pins `haystack-ai==3.6.0`; deny/defer invokes the delegated retriever zero times while a mandatory sibling branch continues. The adapter records hit/miss/failed/unknown without exporting query text, document content, embeddings, or document metadata. The component must be explicitly wired; no global interception or native prediction is claimed.

**License:** The repository-root license is Apache-2.0; verify the exact package release and transitive dependencies before distribution.

**Primary sources:** [components](https://docs.haystack.deepset.ai/docs/components), [pipelines](https://docs.haystack.deepset.ai/docs/pipelines), [retrievers](https://docs.haystack.deepset.ai/docs/retrievers), [hooks](https://docs.haystack.deepset.ai/docs/hooks), [async/cancellation migration notes](https://docs.haystack.deepset.ai/docs/migration), [license](https://github.com/deepset-ai/haystack/blob/main/LICENSE).

### Dify — external knowledge endpoint only; defer a dedicated adapter

**Resource and candidate source.** Dify's Knowledge Retrieval node takes a query variable and selected knowledge bases, then returns chunks for downstream workflow nodes. The documented behavior is ordinary retrieval, not predictive prefetch. A workflow/plugin can call a separate tool, but that does not intercept the built-in Knowledge Retrieval node.

**Enforcement.** Dify documents an External Knowledge API: Dify sends a retrieval request to a user-owned endpoint, which returns chunks. If that endpoint itself owns the retriever, it can evaluate a PrefetchGuard decision before invoking its backend. This is a real pre-execution boundary for an external knowledge base. It is not a supported hook into Dify's internal knowledge-base implementation and does not govern other retrieval paths.

**Outcome and privacy.** The external endpoint can record its own delegate invocation and returned-chunk count, but Dify's request includes query content. The service must keep that payload out of PrefetchGuard records, use opaque correlation identifiers, and separately instrument downstream consumption if usefulness is required. The endpoint also introduces a separately deployed service and API credential/configuration surface.

**License:** Dify's repository-root license is a modified Apache-2.0 license with additional conditions, including restrictions around multi-tenant service use and logo/copyright presentation. This is a material deployment/distribution review item, not an ordinary Apache-2.0 assumption.

**Decision.** Defer a Dify-specific adapter. Reconsider only if a self-hosted external-knowledge service is an explicit product priority and a local test against a pinned Dify release proves the External Knowledge API contract. Do not claim control over Dify's built-in Knowledge Retrieval node.

**Primary sources:** [Knowledge Retrieval node](https://github.com/langgenius/dify-docs/blob/main/en/self-host/use-dify/nodes/knowledge-retrieval.mdx), [External Knowledge API](https://github.com/langgenius/dify-docs/blob/main/en/self-host/use-dify/knowledge/connect-external-knowledge-base.mdx), [workspace tools](https://github.com/langgenius/dify-docs/blob/main/en/self-host/use-dify/workspace/tools.mdx), [license](https://github.com/langgenius/dify/blob/main/LICENSE). The current documentation is not a tested version pin; no Dify compatibility claim is made.

### RAGFlow — no-go for a native retrieval adapter

**Resource and candidate source.** RAGFlow exposes a Retrieval component that searches configured Datasets or memories and returns relevant content. Its Agent workflows can also call Retrieval as a tool, HTTP Request nodes, MCP tools, and custom code. These are explicit workflow capabilities, not evidence of native speculative-prefetch behavior.

**Enforcement.** The documented Retrieval component is a workflow node or Agent tool. The documentation does not expose a supported pre-execution middleware hook around the built-in component's internal retriever/vector-store call. A user can replace a retrieval path with an external service or HTTP/tool call, but that is a different workflow architecture and does not guard the built-in retrieval component.

**Outcome and privacy.** Workflow outputs can reveal returned content and execution results, but this is not a safe metadata-only usefulness signal. A replacement service could instrument its own backend; the native component does not document the required deny-before-execution or outcome contract.

**Decision.** No-go for a native RAGFlow adapter on current evidence. Do not use global monkey-patching, internal Go/Python service hooks, or unsupported plugin assumptions. Reassess only if RAGFlow publishes a stable component extension/interceptor API that runs before the built-in retrieval operation.

**Version and licensing note.** The reviewed documentation is RAGFlow v1.1.0; this is a documentation review, not a tested compatibility claim. Review the exact release and its license before any future distribution.

**License:** The repository-root license is Apache-2.0; verify the exact release and bundled dependencies before distribution.

**Primary sources:** [v1.1.0 basic components and Retrieval](https://ragflow.io/docs/v1.1.0/basic_component), [workflow overview](https://ragflow.io/docs/v1.1.0/agent_overview), [v1.1.0 release notes](https://ragflow.io/docs/v1.1.0/release_notes), [license](https://github.com/infiniflow/ragflow/blob/main/LICENSE).

## Relationship to existing PrefetchGuard integrations

- **LangChain** remains the existing Runnable adapter. LlamaIndex's `BaseRetriever` API is a distinct host surface; the new adapter does not replace or broaden the LangChain support claim.
- **Langflow** remains an explicitly wired trusted server-side component. It is not a global interceptor and is not duplicated by this research.
- **TypeScript MCP middleware** governs explicitly marked tool execution. It does not automatically govern framework-native retriever or vector-store calls.
- **Framework-neutral SDKs and policy contracts** remain the shared implementation boundary. Framework-specific packages stay optional and outside core imports.

## Implementation sequence and gates

1. **Complete:** LlamaIndex adapter — [PR #435](https://github.com/mojtaba-arvin/prefetchguard/pull/435), merged and tested on the exact `llama-index-core==0.14.26` target.
2. **Complete:** Haystack — [PR #439](https://github.com/mojtaba-arvin/prefetchguard/pull/439), exact `haystack-ai==3.6.0` package and synthetic pipeline contract; no global interception.
3. **Deferred:** Dify external knowledge endpoint. No adapter issue until a self-hosted local proof and product-priority decision justify the additional service/API maintenance.
4. **No-go:** RAGFlow native Retrieval integration. Do not create an implementation issue without a documented pre-execution extension point.

## Support and evidence rules

- A documentation reference is not a compatibility test.
- A package import or successful installation is not an integration test.
- A synthetic host test proves only the exact pinned host version and exercised path.
- A post-execution callback cannot satisfy deny-before-execution.
- A hit or returned document is not downstream usefulness; usefulness requires an explicit, privacy-safe consumption signal.
- Never claim global interception when the integration only governs an explicitly wired component, wrapper, external endpoint, or workflow branch.
- Record exact dependency versions and rerun the integration suite before widening a compatibility range.
- License triage from repository-root files: LlamaIndex MIT, Haystack Apache-2.0, Dify modified Apache-2.0 with additional conditions, and RAGFlow Apache-2.0. This is not legal clearance; re-check the exact pinned release, plugins, and transitive dependencies before distribution.

