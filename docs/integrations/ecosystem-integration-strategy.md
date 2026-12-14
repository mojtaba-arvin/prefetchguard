# Ecosystem and integration strategy

**Status:** Initial evidence-backed research; living decision document  
**Research date:** 2026-12-14  
**Parent work:** [#414](https://github.com/mojtaba-arvin/prefetchguard/issues/414)

## 1. Decision summary

PrefetchGuard should integrate at **explicit speculative-prefetch boundaries**, not indiscriminately around ordinary retrieval, agent tool execution, cache operations, or inference requests.

The key feasibility test is not whether a framework has callbacks or telemetry. It is whether an integration receives an externally generated candidate **before** the optional speculative operation, can make a deterministic Allow/Deny/Defer decision, and can prove that Deny/Defer results in zero invocations of the underlying speculative callback while leaving mandatory user-request work unchanged.

PrefetchGuard now implements guarded retriever/component wrappers for LlamaIndex and Haystack, and retains candidate integration surfaces in LangGraph/Semantic Kernel for wrapping explicitly marked speculative tool calls. These are explicit opt-in integration surfaces, not evidence that the frameworks natively generate predictive-prefetch candidates. The Haystack claim is limited to `haystack-ai==3.6.0` and a user-wired pipeline component; deny/defer must prevent delegate calls without suppressing mandatory branches.

vLLM and TensorRT-LLM expose meaningful KV-cache extension and event surfaces, but the reviewed material primarily describes request-driven cache lookup/offload and cache-state events. It does not yet establish a stable external predictive-prefetch admission API suitable for a general PrefetchGuard adapter. Do not start a vLLM adapter on the basis of cache observability alone.

Database/cache, data-platform, CDN, Dify, RAGFlow, CrewAI, and AutoGen assessments remain incomplete. Their status is **research required**, not supported or no-go.

## 2. Product contract and integration gates

PrefetchGuard governs externally generated prefetch candidates. It does not train or run predictors, replace a retrieval/database/inference stack, or decide whether mandatory work for the current user request should execute. See [product boundaries](../product/product-boundaries.md).

Every proposed integration must pass all of these gates:

1. **Candidate identity:** a caller or upstream predictor identifies an operation as optional speculative work. Normal retrieval, normal tool calls, and ordinary request admission are not silently reclassified as prefetch.
2. **Pre-execution boundary:** the integration runs before the underlying speculative callback, query, tool, or resource load.
3. **Enforcement:** Deny and Defer do not invoke the callback. Failure, timeout, malformed policy output, or missing required facts fail closed for speculative work.
4. **Primary-path isolation:** denying speculative work does not suppress mandatory retrieval or fail the primary request.
5. **Outcome attribution:** record the actual callback outcome and, where observable, downstream consumption/usefulness and measured resource cost. Unknown remains unknown.
6. **Privacy:** send only bounded metadata, opaque references, correlation IDs, and approved cost fields. Do not capture prompts, document contents, embeddings, tool arguments/results, credentials, or customer payloads.
7. **Bounded behavior:** cancellation, timeouts, concurrency, retries, idempotency, and telemetry failure are explicitly tested.
8. **Versioned evidence:** exact dependency/host versions and the tested integration topology are recorded. Synthetic tests, package installation, and independent production adoption are separate evidence classes.

A post-execution event hook can support observability, but it does not by itself satisfy enforcement.

## 3. Existing PrefetchGuard baseline

These capabilities are already present and must not be recreated as new integration projects:

| Area | Repository status | Evidence boundary |
|---|---|---|
| Python and TypeScript framework-neutral SDKs | Implemented | Shared decision/provenance contracts and package tests |
| Deterministic policy evaluator | Implemented | Unit/schema tests; injected into optional adapters |
| LangChain Python adapter | Implemented | Explicit retriever callback boundary; declared `langchain-core>=0.3,<2` |
| MCP TypeScript middleware | Implemented | Only explicitly marked speculative tool calls; offline package-install and middleware tests |
| Langflow component | Implemented | Trusted server-side retriever component; only flows wired through it |
| Haystack Python adapter | Implemented | Optional `haystack-ai==3.6.0` package; explicit custom pipeline component with sync/async contract tests; no global interception |
| Langflow host integration | Synthetic host validation | Pinned Langflow 1.13.2 image/digest and synthetic API flow; not all flow paths/releases or independent deployment |
| Collector and dashboard | Implemented optional services | Production Collector profile remains separately deferred in #364 |

See [compatibility matrix](../compatibility.md), the [LangChain adapter](../../packages/adapters/python/langchain/README.md), [MCP middleware](../../packages/adapters/typescript/mcp/README.md), and [Langflow integration](../../packages/adapters/python/langflow/README.md). The agent-orchestration/tool-execution domain is assessed separately in the [agent frameworks assessment](agent-frameworks-assessment.md). The inference-serving and KV-cache domain is assessed in the [inference-serving assessment](inference-serving-assessment.md); database/cache/search systems in the [database/cache/search assessment](database-cache-search-assessment.md); and streaming/data platforms in the [data-platform assessment](data-platform-assessment.md).

The Langflow component is not a global interceptor. The existing AnythingLLM source assessment is also a useful negative example: the inspected vector searches were mandatory primary retrieval, not a proven speculative candidate stream; governing them indiscriminately would break normal RAG behavior. See [AnythingLLM assessment](../operations/anythingllm-integration-assessment.md).

## 4. Research taxonomy and candidate matrix

Status definitions:

- **Existing:** implemented in this repository with the stated evidence boundary.
- **Feasible surface:** official host extension point exists before a delegated operation; a PrefetchGuard-specific speculative candidate path still needs a proof test.
- **Research required:** the current evidence does not establish a safe supported pre-execution boundary.
- **No-go for the inspected path:** the observed operation is mandatory or the available hook is observational/post-execution only. This is path-specific, not a universal product verdict.

| Domain / system | Prefetch object or behavior | Candidate hook / evidence | Current decision |
|---|---|---|---|
| LangChain | RAG documents/chunks and explicitly marked speculative retriever calls | Existing PrefetchGuard adapter wraps the retriever callback before invocation | **Existing** |
| Langflow | Retrieval routed through trusted component | Existing pinned synthetic host integration; explicitly wired component owns retriever call | **Existing; bounded topology** |
| LlamaIndex | Retriever result candidates (documents/nodes); native speculative producer not established | `BaseRetriever.retrieve()` and `_retrieve()` are documented extension points; custom wrapper/subclass can gate an explicitly speculative callback before delegation. Instrumentation/callbacks are event/observability facilities and are not, alone, proof of cancellation/enforcement | **Feasible surface; prototype required** |
| Haystack | Retriever component output/documents | Implemented optional `prefetchguard-haystack` component with `run()` and `run_async()`; explicitly wired into a pipeline, not global interception; exact `haystack-ai==3.6.0` tested in CI | **Existing; implemented** |
| Dify | Knowledge retrieval / tool/plugin operations | Current research has not verified an externally generated prefetch candidate or an enforceable pre-execution extension point for it | **Research required** |
| RAGFlow | Retrieval and agent tool components | Official tool-component documentation describes agent tools, not a distinct speculative-prefetch producer or a global pre-execution guard | **Research required** |
| LangGraph | Agent tool calls | Middleware supports wrapping tool calls and inspecting model-produced tool calls before ToolNode execution. Ordinary agent tool calls are not predictive prefetch; only explicitly marked optional speculative calls qualify | **Feasible surface; candidate contract proof required** |
| Semantic Kernel | Function/plugin invocation | Function invocation filters run before calling `next`, which allows a filter to prevent a function invocation. Ordinary function calls are not predictive prefetch | **Feasible surface; candidate contract proof required** |
| CrewAI | Agent tool calls | Execution hooks include a before-tool-call hook that can block execution by returning false; normal tool calls are not predictive prefetch and exact installed version/topology still need a clean proof | **Feasible surface only for explicitly marked speculative calls; prototype proof required** |
| AutoGen AgentChat | Function/tool calls | Official intervention-handler example intercepts a FunctionCall message before tool execution in a tool-agent routing topology; it is not a universal AssistantAgent prefetch hook and does not establish speculative candidates | **Feasible surface only for explicit routed speculative calls; topology proof required** |
| vLLM | Prefix/KV cache blocks, external KV loads/offload | Prefix caching and KV offloading are documented. KV connector interfaces include request/cache hooks; KV event collection is documented after model execution. The reviewed docs do not yet establish a general external speculative-prefetch admission contract | **Research required; no adapter commitment** |
| TensorRT-LLM | KV-cache blocks and cache reuse events | KV-cache events expose block stored/removed/created/updated state for routing/observability; no verified external prefetch admission/deny hook in the reviewed source | **Research required; event stream alone is insufficient** |
| SGLang / TGI | Prefix/KV cache and model resources | Not yet assessed against exact versioned source and hook contract | **Research required** |
| PostgreSQL / MySQL / ClickHouse / MongoDB | Pages, blocks, query results, object reads | No versioned server extension or client interception proof collected in this pass | **Research required** |
| Redis / Dragonfly / Elasticsearch / OpenSearch | Key/object/query cache warming and search structures | No verified external candidate admission boundary collected in this pass | **Research required** |
| Kafka / Spark / Flink / Feast / Airflow | Data blocks, feature materialization, task inputs, state | Ordinary streaming, scheduling, and caching are not sufficient evidence of predictive prefetch | **Research required** |
| Browser/router / NGINX / Varnish / CDN | Routes, assets, HTTP responses, edge objects | Static resource hints and cache warming must be distinguished from externally predicted optional operations; no safe common control surface verified | **Research required** |

### 4.1 RAG and retrieval findings

**LlamaIndex.** Its official API reference documents `BaseRetriever.retrieve()` and the retriever's underlying retrieval implementation, while its instrumentation module provides event handlers and spans. This supports an explicit wrapper/subclass boundary around an externally marked speculative call. Instrumentation alone is not an enforcement mechanism. The adapter must not block normal query-engine retrieval by default. A first prototype should wrap only calls carrying an explicit PrefetchGuard candidate/context, and prove that Deny/Defer invokes the underlying retriever zero times for both sync and async paths.

**Haystack.** The optional `prefetchguard-haystack` package implements a custom component with sync `run()` and async `run_async()` paths for an explicitly wired speculative pipeline branch. CI pins `haystack-ai==3.6.0` and exercises allow/deny/defer, zero delegate calls on deny/defer, malformed or missing facts, evaluator timeout/failure, cancellation, concurrent components, mandatory sibling-branch execution, outcome attribution, and metadata-only telemetry. This is composition, not global interception or a native predictive-prefetch producer. The support claim is limited to the exact tested dependency and topology.

**Dify and RAGFlow.** Do not create adapters based on the existence of plugins, tools, or retrieval nodes alone. Research must find the exact optional speculative producer and a hook before it executes. If only mandatory knowledge retrieval or ordinary agent tool execution is available, mark that path no-go rather than suppressing required work.

### 4.2 Agent and tool execution findings

**LangGraph.** LangChain's official middleware documentation describes `wrap_tool_call` and model hooks. This is a real tool-execution interception surface. However, an agent's selected tool call is generally normal work required by the current task. PrefetchGuard may govern it only when the caller explicitly marks it as optional speculative work and supplies a candidate identity; it must not become a generic agent authorization or safety layer.

**Semantic Kernel.** Microsoft documents function invocation filters that execute before the function and proceed through a `next` delegate. Not calling `next` prevents the invocation. This is technically enforceable, but normal function invocation is not itself prefetch. A candidate adapter must require an explicit speculative marker and keep normal plugin/function calls unchanged.

**AutoGen.** The official Core intervention-handler example intercepts a `FunctionCall` message on its way to a tool agent and can drop/deny it before execution. This is a real enforcement surface for that message-routing topology, but it is not proof of a universal hook for every AgentChat `AssistantAgent` tool path, nor does it mean normal tool calls are prefetch. Any future integration must pin the topology/version and require an explicit speculative marker. **CrewAI.** Its official repository documentation describes before-tool-call execution hooks that can block a tool call by returning false. This is a supported pre-execution surface, but ordinary agent tool use is not predictive prefetch. A PrefetchGuard integration must require an explicit optional/speculative marker, prove the exact CrewAI version and hook ordering, and avoid changing normal tool behavior.

### 4.3 Inference and model-serving findings

vLLM documents prefix caching, KV offloading, and KV connector hooks. The connector interface includes request-time and KV-cache loading decisions; the KV connector event retrieval API is documented as being called after model execution. These are important extension surfaces, but they currently describe request-driven KV reuse/transfer and cache lifecycle rather than a generic external predictor submitting optional prefetch candidates. A future study must prove a separate speculative load can be admitted/denied without affecting the request's required KV restoration.

TensorRT-LLM documents buffered and streaming KV-cache events for external cache-aware routing. Those events report cache state changes; they are not, by themselves, a pre-execution veto point. A separate supported admission hook is required before an adapter is justified.

### 4.4 Data, database, cache, and delivery domains

Early product-specific findings narrow the broad domain:

- **MySQL InnoDB** has genuine internal predictive read-ahead: linear read-ahead predicts the next extent after sequential page access, while random read-ahead uses page-residency patterns. Its public controls tune the engine's own heuristics and expose read-ahead/eviction counters. This is evidence of native prefetch, but not of an external candidate API where PrefetchGuard can veto an individual speculative read. Do not build an adapter around configuration knobs or counters.
- **Redis** documents an application-managed prefetch-cache pattern: an application loads a reference-data working set into Redis and a separate sync worker keeps it current. This is a plausible application-owned loader boundary, but not a Redis server-side predictor or global Redis hook. A product-specific integration is justified only if it governs the loader's externally generated optional candidates and preserves source-of-truth consistency.
- **OpenSearch** documents request/query caching and eager filter-bitset loading. These accelerate repeated work, but the reviewed settings are cache controls, not evidence of an externally predicted candidate stream or per-candidate pre-execution veto.
- **Kafka** consumer fetch settings such as `fetch.min.bytes` tune batching/latency; they do not establish predictive prefetch. **Spark** RDD persistence is lazy caching of computed partitions, not a prediction interface. **Airflow** task callbacks are lifecycle callbacks; the official documentation notes that state callbacks run after task completion, while `on_execute_callback` runs immediately before task execution. Neither fact alone establishes speculative-prefetch candidates.
- **NGINX** documents background cache update and stale response behavior. These are cache freshness/refresh mechanisms; no external predictive candidate API with per-item Deny/Defer was verified. **Cloudflare Cache Reserve** is persistent cache storage and should not be mistaken for prefetch admission.

The next pass must still assess PostgreSQL, ClickHouse, MongoDB, Dragonfly, Elasticsearch, Flink, Feast, Varnish, and browser/router prefetch against exact source/version hooks. For each product, identify whether a public extension point makes the decision before I/O, and how cache invalidation, consistency, tenancy, cancellation, and measured usefulness are handled.

## 5. Initial prioritization

The following scores are **initial research estimates**, not measured adoption statistics or a final product commitment. Scores use a 1–5 scale. Maintenance cost is scored inversely: 5 means relatively low expected maintenance cost. Evidence confidence is recorded separately.

Weights: product fit 30%, pre-execution enforcement 25%, ecosystem reach 20%, outcome/evidence 15%, maintenance cost 10%.

| Candidate | Fit | Enforce | Reach | Evidence | Maintenance | Weighted estimate | Confidence / disposition |
|---|---:|---:|---:|---:|---:|---:|---|
| LlamaIndex explicit speculative retriever wrapper | 5 | 4 | 4 | 3 | 3 | 4.05/5 | Medium; first RAG prototype candidate |
| Haystack guarded pipeline component | 5 | 4 | 3 | 3 | 4 | 3.95/5 | Medium; second RAG prototype candidate |
| LangGraph explicit speculative tool middleware | 3 | 5 | 5 | 3 | 3 | 3.90/5 | Medium; only if explicit speculative use case is demonstrated |
| Semantic Kernel explicit speculative function filter | 3 | 5 | 3 | 3 | 4 | 3.60/5 | Medium; candidate after contract proof |
| vLLM KV connector speculative-load boundary | 5 | 2 | 4 | 2 | 2 | 3.30/5 | Low; research only, no adapter commitment |
| TensorRT-LLM KV event integration | 4 | 1 | 3 | 2 | 2 | 2.55/5 | Low; events alone do not enforce |
| Dify / RAGFlow | 4 | 1 | 4 | 1 | 2 | 2.60/5 | Low; insufficient verified hook evidence |
| Database/cache/CDN products | 4 | 1 | 5 | 1 | 1 | 2.70/5 | Low; too broad until product-specific hooks are verified |

A high ecosystem-reach score cannot compensate for a missing pre-execution enforcement point. Scores should be revised when exact versions, reproducible tests, and product-specific adoption data are available.

## 6. Proposed delivery sequence

1. **LlamaIndex feasibility prototype:** create an optional adapter around an explicitly marked speculative retriever callback. Test sync and async allow/deny/defer, evaluator timeout/failure, cancellation, outcome attribution, and zero underlying calls on deny/defer. Do not intercept normal retrieval.
2. **Complete:** Haystack adapter — [PR #439](https://github.com/mojtaba-arvin/prefetchguard/pull/439), optional package tested against `haystack-ai==3.6.0`; explicit pipeline wiring only, with mandatory-branch isolation.
3. **Agent middleware contract:** prove explicit speculative markers through LangGraph and Semantic Kernel hooks. Keep ordinary tool/function calls unchanged. Choose one host for an initial adapter only after a real use case is demonstrated.
4. **Inference connector research:** inspect exact pinned vLLM and TensorRT-LLM versions and upstream code to determine whether external speculative KV loads can be independently admitted/denied.
5. **Product-specific infrastructure research:** assess databases, caches, data platforms, and delivery systems separately; do not create one generic adapter for unrelated semantics.
6. **Reconcile:** update this matrix and create narrow implementation issues only after the feasibility gates pass.

Each adapter issue must define owned paths, exact dependency bounds, optional extras, supported host versions, a clean-install test, positive and negative invocation-count tests, primary-path isolation, privacy tests, and compatibility evidence. Do not publish a release merely for documentation changes. Release only when a shipped package/API or support matrix change warrants a new version and the release workflow verifies the exact artifacts.

## 7. Evidence and source register

Primary documentation reviewed for this initial pass:

### Existing PrefetchGuard contracts
- [Product boundaries](../product/product-boundaries.md)
- [Compatibility matrix](../compatibility.md)
- [LangChain adapter guide](../../packages/adapters/python/langchain/README.md)
- [MCP middleware guide](../../packages/adapters/typescript/mcp/README.md)
- [Langflow integration guide](../../packages/adapters/python/langflow/README.md)
- [AnythingLLM retrieval-boundary assessment](../operations/anythingllm-integration-assessment.md)

### RAG and retrieval
- [LlamaIndex retriever API reference](https://developers.llamaindex.ai/python/framework-api-reference/retrievers/)
- [LlamaIndex retriever guide](https://developers.llamaindex.ai/python/framework/module_guides/querying/retriever/)
- [LlamaIndex instrumentation](https://developers.llamaindex.ai/python/framework/module_guides/observability/instrumentation/)
- [Haystack custom components](https://docs.haystack.deepset.ai/docs/custom-components)
- [Haystack components and pipeline behavior](https://docs.haystack.deepset.ai/docs/components)
- [Haystack pipeline execution](https://docs.haystack.deepset.ai/docs/pipelines)
- [Dify Plugin CLI and plugin types](https://github.com/langgenius/dify-docs/blob/main/en/develop-plugin/getting-started/cli.mdx)
- [Dify workspace tools](https://github.com/langgenius/dify-docs/blob/main/en/self-host/use-dify/workspace/tools.mdx)
- [RAGFlow tool components](https://ragflow.io/docs/v1.0.0/tool_components)

### Agent and tool execution
- [LangChain custom middleware hooks](https://docs.langchain.com/oss/python/langchain/middleware/custom)
- [Semantic Kernel filters](https://learn.microsoft.com/en-us/semantic-kernel/concepts/enterprise-readiness/filters/)
- [AutoGen tool-use intervention handler](https://microsoft.github.io/autogen/stable/user-guide/core-user-guide/cookbook/tool-use-with-intervention.html)
- [CrewAI execution hooks](https://github.com/crewAIInc/crewAI/blob/main/docs/v1.13.0/en/learn/execution-hooks.mdx)

### Database, cache, data platform, and delivery
- [MySQL InnoDB read-ahead prefetch](https://dev.mysql.com/doc/refman/8.4/en/innodb-performance-read_ahead.html)
- [MySQL InnoDB buffer pool and read-ahead behavior](https://dev.mysql.com/doc/refman/8.4/en/innodb-buffer-pool.html)
- [Redis prefetch-cache application pattern](https://redis.io/docs/latest/develop/use-cases/prefetch-cache/)
- [Redis keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/)
- [OpenSearch cache settings](https://docs.opensearch.org/latest/search-plugins/caching/index/)
- [OpenSearch index settings and index warmer controls](https://docs.opensearch.org/latest/install-and-configure/configuring-opensearch/index-settings/)
- [Apache Kafka consumer configuration](https://kafka.apache.org/40/configuration/consumer-configs/)
- [Apache Spark RDD persistence](https://spark.apache.org/docs/latest/rdd-programming-guide.html)
- [Apache Airflow callbacks](https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/logging-monitoring/callbacks.html)
- [NGINX proxy cache and background update](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [Cloudflare Cache Reserve](https://developers.cloudflare.com/cache/advanced-configuration/cache-reserve/)

### Inference and KV cache
- [vLLM automatic prefix caching](https://docs.vllm.ai/en/v0.15.0/design/prefix_caching/)
- [vLLM KV offloading](https://docs.vllm.ai/en/latest/features/kv_offloading_usage/)
- [vLLM KV connector API](https://docs.vllm.ai/en/stable/api/vllm/distributed/kv_transfer/kv_connector/v1/)
- [TensorRT-LLM KV cache](https://github.com/NVIDIA/TensorRT-LLM/blob/main/docs/source/features/kvcache.md)

A link in this register establishes the existence of the cited documentation, not production adoption or compatibility beyond the documented/tested version. Unreviewed systems remain explicitly unqualified.
