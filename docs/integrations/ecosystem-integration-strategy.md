# Ecosystem and integration strategy

**Status:** Research complete; living decision document  
**Research date:** 2026-12-14  
**Parent work:** [#414](https://github.com/mojtaba-arvin/prefetchguard/issues/414)

## 1. Decision summary

PrefetchGuard integrates at **explicit speculative-prefetch boundaries**. It must not indiscriminately wrap ordinary retrieval, agent tool execution, cache operations, inference requests, stream consumption, or required application work.

The feasibility test is whether a trusted upstream producer supplies an explicitly optional candidate **before** the underlying operation, the integration can make a deterministic Allow/Deny/Defer decision, and Deny/Defer results in zero invocations of the speculative callback while mandatory user-request work remains unchanged.

**Implemented in this repository:**
- LlamaIndex retriever wrapper, tested against exactly llama-index-core==0.14.26 ([PR #435](https://github.com/mojtaba-arvin/prefetchguard/pull/435)).
- Haystack pipeline component, tested against exactly haystack-ai==3.6.0 and Python >=3.11 ([PR #439](https://github.com/mojtaba-arvin/prefetchguard/pull/439)).
- Existing LangChain, MCP TypeScript, Langflow, SDK, policy, collector, and dashboard surfaces, each with its own stated evidence boundary.

**Research completed:** RAG frameworks, agent/tool frameworks, inference serving/KV cache, databases/caches/search, streaming/data platforms, feature stores, browser navigation speculation, reverse proxies, and CDN/edge cache APIs. The assessments do not identify a native predictive-prefetch producer in the reviewed systems.

**Conditional candidate boundaries, not adapter commitments:**
- Browser Speculation Rules: the application/server/edge can gate which future-navigation rules it emits.
- Airflow: a task-level pre_execute hook can skip an explicitly optional task before operator execution.
- PostgreSQL pg_prewarm and ClickHouse SYSTEM PREWARM MARK CACHE: a client that exclusively owns the explicit command can gate it before I/O/cache population.
- Varnish: VCL can deny a dedicated authenticated warm request before backend fetch.
- Cloudflare Workers: Worker code can gate before origin fetch and cache.put, but the cache is Worker/private and data-center local.

These are narrow, product-specific seams. No product demand, external predictor, resource budget, or end-to-end usefulness evidence has yet justified another adapter. Do not create an implementation issue solely because a callback, cache API, scheduler, or prewarm command exists.

## 2. Product contract and integration gates

PrefetchGuard governs externally generated prefetch candidates. It does not train or run predictors, replace a retrieval/database/inference stack, or decide whether mandatory work for the current user request should execute. See [product boundaries](../product/product-boundaries.md).

Every proposed integration must pass all of these gates:

1. **Candidate identity:** a caller or upstream predictor identifies an operation as optional speculative work. Normal retrieval, normal tool calls, ordinary request admission, stream consumption, and routine maintenance are not silently reclassified as prefetch.
2. **Pre-execution boundary:** the integration runs before the underlying speculative callback, query, tool, network request, or resource load.
3. **Enforcement:** Deny and Defer do not invoke the callback. Failure, timeout, malformed policy output, or missing required facts fail closed for speculative work.
4. **Primary-path isolation:** denying speculative work does not suppress mandatory retrieval, required workflow branches, or the primary user request.
5. **Outcome attribution:** record the actual callback outcome and, where observable, downstream consumption/usefulness and measured resource cost. Unknown remains unknown.
6. **Privacy:** send only bounded metadata, opaque references, correlation IDs, and approved cost fields. Do not capture prompts, document contents, embeddings, tool arguments/results, credentials, query parameters, customer records, or raw feature values.
7. **Bounded behavior:** cancellation, timeouts, concurrency, retries, idempotency, eviction, resource budgets, and telemetry failure are explicitly tested.
8. **Versioned evidence:** exact dependency/host versions and tested topology are recorded. Documentation inspection, synthetic tests, package installation, and independent production adoption are separate evidence classes.

A post-execution event hook can support observability, but it does not by itself satisfy enforcement. An ordinary query, cache hit, read-ahead heuristic, or current-request lookup is not predictive prefetch.

## 3. Existing PrefetchGuard baseline

These capabilities are already present and must not be recreated as new integration projects:

| Area | Repository status | Evidence boundary |
|---|---|---|
| Python and TypeScript framework-neutral SDKs | Implemented | Shared decision/provenance contracts and package tests |
| Deterministic policy evaluator | Implemented | Unit/schema tests; injected into optional adapters |
| LangChain Python adapter | Implemented | Explicit retriever callback boundary; declared langchain-core >=0.3,<2 |
| LlamaIndex Python adapter | Implemented | Explicit retriever wrapper; tested only against llama-index-core==0.14.26 |
| Haystack Python adapter | Implemented | Optional haystack-ai==3.6.0 package; explicit pipeline component; sync/async tests; no global interception |
| MCP TypeScript middleware | Implemented | Only explicitly marked speculative tool calls; offline package-install and middleware tests |
| Langflow component | Implemented | Trusted server-side retriever component; only flows wired through it |
| Langflow host integration | Synthetic host validation | Pinned Langflow 1.14.0 image/index digest `sha256:d61d923ad1bc8b6f785f228b14220ff40ade9236e5b64bbf840efe9fd2edc1db`; PR [#450](https://github.com/mojtaba-arvin/prefetchguard/pull/450), exact Docker/API acceptance [run #49317880622](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49317880622); qualifies only the pinned image and synthetic flow, not arbitrary flow paths/releases or independent deployment |
| Collector and dashboard | Implemented optional services | Production Collector profile remains separately deferred in #364 |

See the [compatibility matrix](../compatibility.md), [LangChain adapter](../../packages/adapters/python/langchain/README.md), [LlamaIndex adapter](../../packages/adapters/python/llamaindex/README.md), [Haystack adapter](../../packages/adapters/python/haystack/README.md), [MCP middleware](../../packages/adapters/typescript/mcp/README.md), and [Langflow integration](../../packages/adapters/python/langflow/README.md).

Detailed assessments:
- [RAG and retrieval frameworks](rag-frameworks-assessment.md)
- [Agent frameworks and tool execution](agent-frameworks-assessment.md)
- [Inference serving and KV cache](inference-serving-assessment.md)
- [Database, cache, and search systems](database-cache-search-assessment.md)
- [Data platforms, streaming, browser, and edge delivery](data-platform-assessment.md)

The Langflow component is not a global interceptor. The existing AnythingLLM source assessment is also a useful negative example: the inspected vector searches were mandatory primary retrieval, not a proven speculative candidate stream; governing them indiscriminately would break normal RAG behavior. See [AnythingLLM assessment](../operations/anythingllm-integration-assessment.md).

## 4. Research taxonomy and candidate matrix

Status definitions:

- **Existing:** implemented in this repository with the stated evidence boundary.
- **Feasible surface:** official host extension point exists before a delegated operation, but a PrefetchGuard-specific candidate path still needs a product/use-case proof.
- **Conditional client/app-level candidate:** a public command, task hook, or rule-emission boundary can be gated, but it is narrow and not a general server-side adapter.
- **No-go for inspected path:** the observed operation is mandatory, reactive, internal-only, or lacks a supported pre-execution veto.
- **Research complete:** the reviewed evidence is sufficient for a go/no-go decision; it does not imply compatibility or production adoption.

| Domain / system | Prefetch object or behavior | Candidate hook / evidence | Current decision |
|---|---|---|---|
| LangChain | RAG documents/chunks and explicitly marked speculative retriever calls | Existing adapter wraps the retriever callback before invocation | **Existing** |
| Langflow | Retrieval routed through trusted component | Existing pinned synthetic host integration; explicitly wired component owns retriever call | **Existing; bounded topology** |
| LlamaIndex | Retriever result candidates (documents/nodes) | Existing explicit wrapper around BaseRetriever sync/async delegation; exact tested host pin | **Existing; implemented** |
| Haystack | Retriever component output/documents | Existing optional custom component with sync run and async run_async; deny/defer zero delegate calls and mandatory sibling isolation | **Existing; implemented** |
| Dify | Knowledge retrieval / tool/plugin operations | External Knowledge API can call a user-owned retrieval endpoint; no hook into the built-in Knowledge Retrieval node | **Defer; external endpoint only** |
| RAGFlow | Retrieval and agent tool components | No documented hook wraps the built-in Retrieval component before its internal operation | **No-go for native retrieval adapter** |
| LangGraph | Agent tool calls | ToolNode wrap_tool_call / awrap_tool_call can short-circuit before execution; ordinary tool calls are not predictive | **Feasible surface; defer adapter** |
| CrewAI | Agent tool calls | Versioned before_tool_call hook can block; exact host version/topology and explicit candidate marker still required | **Feasible surface; defer adapter** |
| AutoGen | Function/tool calls | Intervention handler gates FunctionCall only in explicit ToolAgent routing topology; not a universal hook | **Constrained; no generic adapter** |
| Semantic Kernel | Function/plugin invocation | Function filters can skip the next delegate, but Microsoft identifies Agent Framework as the successor | **No new adapter recommended** |
| Microsoft Agent Framework | Agent tool/function calls | Version 1.0 docs describe pre_tool_call hooks and function middleware; no local test or native predictor | **Promising follow-up candidate; no adapter now** |
| MCP client/server dispatch | Explicitly marked speculative tool calls | Existing PrefetchGuard MCP middleware; MCP itself defines tools/call, not prediction | **Existing; do not duplicate** |
| vLLM | Prefix/KV cache blocks, external KV transfer | Connector abstractions transfer KV for real producer/consumer requests; no stable external predictive admission API identified | **No adapter now** |
| SGLang | Radix/HiCache prefix state and storage prefetch | Inspected prefetch path is internal and driven by an existing request; no stable external policy boundary | **No adapter now** |
| TGI | Request queues, batches, model-server dispatch | Router owns live request buffering/batching; no public predictive cache-warm hook identified | **No adapter now** |
| TensorRT-LLM | KV-cache blocks, offload, cache events | KV Cache Connector is a data-plane extension; events are observations; disk prefetch stages blocks for queued requests | **No adapter now; data-plane only** |
| PostgreSQL | Relation/index pages | pg_prewarm accepts relation and bounded block range; a client that owns the command can gate before sending it | **Conditional client-level candidate; no adapter now** |
| ClickHouse | MergeTree mark cache | SYSTEM PREWARM MARK CACHE is an explicit table-level command; a client can gate it before execution | **Conditional table-level candidate; no adapter now** |
| MySQL / MongoDB | Buffer-pool/WiredTiger pages and read-ahead | Internal heuristics, cache sizing, or restart restoration; no external per-candidate prewarm gate identified | **No adapter** |
| Redis / Dragonfly | Object/key cache and working-set preload | Application-managed data sync or ordinary GET/SET; no distinct server-side predicted-key hook | **No server adapter** |
| Elasticsearch / OpenSearch | Query/request cache and search structures | Reactive query cache and invalidation; no public cache-entry insertion/prefetch hook identified | **No adapter** |
| Kafka | Topic/partition records | Fetch is part of consuming current offsets and group ownership | **No predictive consumer adapter** |
| Flink | Async enrichment for input records | Async I/O is bounded lookup for a record already in the stream | **No predictive adapter** |
| Spark | Dataset/RDD partitions | cache/persist is lazy and materializes through a real action | **No adapter** |
| Feast | Online features and materialization | get_online_features serves the current prediction; materialization/precomputed vectors are feature-store lifecycle operations | **No predictive adapter** |
| Airflow | Optional warm-up tasks | pre_execute runs before operator.execute and can skip a task; the DAG/predictor must mark it speculative | **Conditional task-level candidate; no adapter now** |
| Snowflake / BigQuery / Databricks | Query results, warehouse/disk/BI cache | Reactive result reuse or engine-managed cache/optimization; no external candidate-level prewarm API identified | **No adapter** |
| Browser Speculation Rules | Future navigation document prefetch/prerender | Server/app/edge can gate rule emission before the browser sees it; browser may ignore/cancel | **Conditional application-level candidate; no adapter now** |
| NGINX | Proxy cache objects | Background update is stale-request driven; synthetic warm requests are ordinary HTTP requests | **No native prefetch adapter** |
| Varnish | HTTP cache objects | VCL can deny an authenticated dedicated warm request before backend fetch | **Conditional self-hosted edge pattern; no adapter now** |
| Cloudflare Workers | Worker-owned HTTP cache | Worker can gate before origin fetch and cache.put; cache is Worker/private and data-center local | **Vendor-specific candidate; no generic CDN adapter** |

### 4.1 RAG and retrieval findings

LlamaIndex and Haystack are now implemented, with their exact tested dependency pins and evidence boundaries recorded in the [RAG assessment](rag-frameworks-assessment.md). Neither framework natively supplies predictive candidates; callers must explicitly identify the optional speculative branch.

Dify exposes an external-knowledge endpoint that can own a separately implemented retriever, but it does not intercept Dify's built-in Knowledge Retrieval node. RAGFlow's reviewed native Retrieval component has no documented pre-execution interceptor. The decision is therefore defer for Dify's external endpoint and no-go for a native RAGFlow adapter.

### 4.2 Agent and tool execution findings

The [agent-framework assessment](agent-frameworks-assessment.md) distinguishes documented execution hooks from predictive candidate generation. LangGraph and CrewAI have feasible pre-tool wrappers/hooks; AutoGen's documented intervention handler is limited to explicit ToolAgent routing. Semantic Kernel should not receive a new adapter while Microsoft positions Agent Framework as its successor. Microsoft Agent Framework is a promising future candidate, but no package was tested and no implementation issue is justified yet.

The existing MCP middleware already governs explicitly marked speculative tool calls. Do not create a duplicate MCP integration. Ordinary agent/tool execution must remain unchanged unless an upstream predictor marks a candidate as optional.

### 4.3 Inference and model-serving findings

The [inference-serving assessment](inference-serving-assessment.md) finds no stable external predictive admission hook in the reviewed vLLM, SGLang, TGI, or TensorRT-LLM surfaces. vLLM/TensorRT-LLM connectors are primarily KV transfer/data-plane interfaces; SGLang's inspected prefetch path is internal and request-driven; TGI's router manages live requests. Model-weight loading is a deployment lifecycle concern, distinct from request-scoped KV/prefix-cache warming.

### 4.4 Database, cache, data-platform, and delivery findings

The [database/cache/search assessment](database-cache-search-assessment.md) identifies PostgreSQL pg_prewarm as a bounded relation/block-range operation and ClickHouse mark-cache prewarm as a table-level command. Both can be gated by a client that exclusively owns the explicit command, but neither establishes a general server-side candidate API or downstream usefulness attribution. MySQL read-ahead, WiredTiger, Redis/Dragonfly object caching, and Elasticsearch/OpenSearch query caches remain engine- or application-managed.

The [data-platform and delivery assessment](data-platform-assessment.md) finds that Kafka fetch, Flink Async I/O, Spark cache materialization, Feast online feature retrieval, Snowflake/BigQuery result caching, and Databricks disk/Predictive I/O are current-request or engine-managed behaviors. Airflow pre_execute is a task-level skip boundary, not a predictor. Browser Speculation Rules provide an application-owned rule-emission boundary; Varnish can gate a dedicated warm request before backend fetch; NGINX background update is stale-request driven; Cloudflare Workers cache is vendor-specific and local to the executing data center.

## 5. Prioritization and implementation disposition

The scores below are **initial research estimates**, not measured adoption statistics or performance benchmarks. The original weights remain product fit 30%, pre-execution enforcement 25%, ecosystem reach 20%, outcome/evidence 15%, and maintenance cost 10%. Maintenance is scored inversely: 5 means lower expected burden.

| Candidate | Prior weighted estimate | Current evidence/disposition |
|---|---:|---|
| LlamaIndex explicit speculative retriever wrapper | 4.05/5 | **Implemented** in PR #435; exact tested pin llama-index-core==0.14.26 |
| Haystack guarded pipeline component | 3.95/5 | **Implemented** in PR #439; exact tested pin haystack-ai==3.6.0 |
| LangGraph explicit speculative tool middleware | 3.90/5 | Pre-execution hook confirmed; no native predictor; defer adapter pending product use case |
| Semantic Kernel explicit speculative function filter | 3.60/5 | No new adapter recommended; assess Microsoft Agent Framework only if product demand exists |
| vLLM KV connector speculative-load boundary | 3.30/5 | No stable external candidate gate; data-plane transfer only |
| TensorRT-LLM KV event integration | 2.55/5 | Events/connector alone do not enforce a predictive candidate decision |
| Dify / RAGFlow | 2.60/5 | Dify external knowledge endpoint only; RAGFlow native retrieval no-go |
| Database/cache/CDN products | 2.70/5 | Too broad for one score; see conditional pg_prewarm, ClickHouse mark cache, browser, Airflow, Varnish, and Cloudflare boundaries in detailed assessments |

The conditional boundaries are not implementation priorities until an actual product use case, trusted external predictor, resource budget, and test environment are identified. The domain assessments rank their own narrow candidates; do not infer one generic adapter from those scores.

## 6. Delivery sequence and remaining work

1. **Complete:** LlamaIndex adapter — [PR #435](https://github.com/mojtaba-arvin/prefetchguard/pull/435), exact tested llama-index-core==0.14.26.
2. **Complete:** Haystack adapter — [PR #439](https://github.com/mojtaba-arvin/prefetchguard/pull/439), exact tested haystack-ai==3.6.0; explicit pipeline wiring and mandatory-branch isolation.
3. **Complete:** RAG/framework research — [#415](https://github.com/mojtaba-arvin/prefetchguard/issues/415) and [#416](https://github.com/mojtaba-arvin/prefetchguard/issues/416).
4. **Complete:** Inference, database/cache, and data-platform/application-delivery research — [#417](https://github.com/mojtaba-arvin/prefetchguard/issues/417), [#418](https://github.com/mojtaba-arvin/prefetchguard/issues/418), and [#419](https://github.com/mojtaba-arvin/prefetchguard/issues/419).
5. **No generic adapter is authorized by research alone.** If product demand emerges, open one narrow implementation issue for one conditional boundary (for example browser rule emission, PostgreSQL pg_prewarm, ClickHouse mark-cache prewarm, Airflow optional warm-up task, or a Varnish warm endpoint). Each issue must name the predictor, resource identity, supported host version, exact pre-execution gate, budget, outcome evidence, and primary-path isolation tests.
6. **Keep no-go paths closed** unless an upstream-supported extension point changes. Do not use private scheduler internals, global monkey-patching, ordinary query execution, or post-execution callbacks as substitutes for a pre-execution decision.
7. **Reconcile the roadmap:** all scoped research issues are closed by their merged evidence documents. The parent roadmap can close once this strategy document is merged.

Each adapter issue must define owned paths, exact dependency bounds, optional extras, supported host versions, a clean-install test, positive and negative invocation-count tests, primary-path isolation, privacy tests, and compatibility evidence. Do not publish a release merely for documentation changes. Release only when a shipped package/API or support matrix change warrants a new version and the release workflow verifies the exact artifacts.

## 7. Evidence and source register

- [RAG and retrieval framework assessment](rag-frameworks-assessment.md) — LlamaIndex, Haystack, Dify, RAGFlow.
- [Agent framework and tool-execution assessment](agent-frameworks-assessment.md) — LangGraph, CrewAI, AutoGen, Semantic Kernel, Microsoft Agent Framework, MCP.
- [Inference-serving and KV-cache assessment](inference-serving-assessment.md) — vLLM, SGLang, TGI, TensorRT-LLM.
- [Database/cache/search assessment](database-cache-search-assessment.md) — PostgreSQL, MySQL, ClickHouse, MongoDB, Redis, Dragonfly, Elasticsearch, OpenSearch.
- [Data-platform and application-delivery assessment](data-platform-assessment.md) — Kafka, Flink, Spark, Feast, Airflow, Snowflake, BigQuery, Databricks, browser Speculation Rules, NGINX, Varnish, Cloudflare Workers.
- [Product boundaries](../product/product-boundaries.md)
- [Compatibility matrix](../compatibility.md)
- [AnythingLLM retrieval-boundary assessment](../operations/anythingllm-integration-assessment.md)

A link in this register establishes the existence of the cited documentation, not production adoption or compatibility beyond the documented/tested version. Unreviewed systems remain explicitly unqualified.
