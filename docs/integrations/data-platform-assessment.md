# Data-platform, streaming, and warehouse integration assessment

**Scope:** research-only assessment for issue [#419](https://github.com/mojtaba-arvin/prefetchguard/issues/419), under ecosystem roadmap [#414](https://github.com/mojtaba-arvin/prefetchguard/issues/414).  
**Evidence cut-off:** 2026-12-14.  
**Evidence class:** official documentation and upstream source inspection only. No cluster, warehouse, streaming job, or paid cloud service was provisioned or exercised.

## Executive decision

The assessed data platforms already implement request-driven fetch buffering, asynchronous enrichment, dataset caching, query-result reuse, or automatic storage/cache optimization. Those features do not by themselves provide a future candidate that PrefetchGuard can admit or deny before the resource operation starts.

- **Kafka:** consumer fetch buffering is part of consuming the current partition offsets. A second speculative consumer can affect group membership, offsets, ordering, and delivery semantics. No independent predictive-prefetch API was identified.
- **Flink:** Async I/O is a bounded, retryable lookup for an input record already in the stream. It has capacity, timeout, ordering, checkpoint, and backpressure semantics; it is not a future-record predictor.
- **Spark:** cache/persist is lazy and becomes materialized through an action. A warm-up action is a real compute job, not a separate predictive cache hook.
- **Snowflake and BigQuery:** result caches are reactive to exact queries and data/security eligibility. Warehouse/BI caches are populated by actual query access or automatic policy.
- **Databricks:** disk cache is automatic on supported compute; Predictive I/O and predictive optimization are engine-managed features. CACHE SELECT is ignored on SQL warehouses and Databricks Runtime 14.2+.
- **Feast:** online feature retrieval serves the current prediction request; materialization and precomputed feature vectors are feature-store lifecycle operations, not future-candidate prefetch.
- **Airflow:** operator pre_execute is a documented pre-execute gate and can skip a task before execute; it is a task-level seam, not a native predictor.
- **Browser Speculation Rules:** an application or edge worker can gate which prefetch/prerender rules it emits before the browser sees them. The browser remains free to ignore, cancel, or limit speculation.
- **NGINX/Varnish/CDN:** NGINX background update is stale-request driven; Varnish VCL can gate a dedicated synthetic warm request; Cloudflare Workers can gate a Worker-owned fetch/cache.put path. These are request/worker-specific patterns, not a universal CDN prefetch API.
- **No generic data-platform or CDN adapter is recommended.** Browser speculation rules and Airflow pre_execute are the clearest opt-in enforcement seams, but require a real candidate producer and product use case. Keep ingestion, CDC, stream processing, and warehouse maintenance in their native owners.

## Resource taxonomy

| Resource | Owner | Typical warm/population trigger | PrefetchGuard boundary |
|---|---|---|---|
| Kafka records / consumer buffers | Consumer group and broker fetch protocol | Consumer fetches from its committed/current offsets | No speculative consumer without an offset/ownership design; a fetch is consumption, not a cache-only read. |
| Stream enrichment lookup | Flink operator and external lookup service | Async lookup for a record already admitted to the stream | A policy wrapper can gate a current record's lookup, but that is normal record processing, not future prefetch. |
| Spark dataset / RDD cache | Spark application and executor block manager | Dataset cache/persist followed by an action | A cache call is lazy; materialization requires a real Spark job and consumes executor memory. |
| Warehouse query result | Snowflake / BigQuery result cache | An eligible query executes and its result is persisted | Re-running a query is real compute or a reactive cache lookup, not a separate warm API. |
| Warehouse data / local disk cache | Warehouse engine or compute node | Actual scans populate local/BI cache; built-in optimizer selects data | No external candidate hook identified; cache ownership and eviction remain with the engine. |
| Delta/warehouse maintenance | Databricks predictive optimization or warehouse maintenance | Scheduled/automatic OPTIMIZE, VACUUM, ANALYZE, statistics refresh | Maintenance is not a speculative request candidate and must not be wrapped as one. |

## Platform evidence matrix

| Platform | Documented capability | Supported extension / enforcement point | Predictive candidate boundary? | Disposition |
|---|---|---|---|---|
| **Apache Kafka** | Consumer fetch requests batch records from named topic partitions and offsets. Consumer configs bound fetch size and wait behavior; multiple fetches can be in flight. | Consumer API and broker Fetch protocol; the application owns poll/commit and group membership. | **No independent cache-only boundary.** Fetching advances consumer state and participates in delivery semantics. | **No adapter.** Do not create a speculative consumer that can change offsets or rebalances. |
| **Apache Flink** | Async I/O operators issue concurrent lookups for input records with per-subtask capacity, timeout, retry, and ordered/unordered output modes. Capacity exhaustion creates backpressure. | AsyncFunction / AsyncWaitOperator and Table async lookup configuration. | **Only for the current input record.** The function can gate a lookup before calling the external system, but the record is already in the job graph. | **No predictive adapter.** Keep record-level policy in the Flink application unless a future-record predictor and explicit candidate contract exist. |
| **Apache Spark** | DataFrame/RDD cache and persist store partitions in executor memory/disk; materialization is lazy and occurs when an action computes the dataset. | DataFrame.cache/persist and catalog cache APIs; application code controls the action and unpersist lifecycle. | **No separate warm operation.** A warm-up action executes the dataset plan and can scan/compute the entire selected data. | **No adapter.** A job scheduler or application can own intentional materialization; PrefetchGuard should not wrap arbitrary Spark actions. |
| **Feast** | Online feature retrieval returns current feature values; materialization loads offline features into the online store; feature services can precompute online vectors. | SDK get_online_features, materialize/materialize_incremental, feature-server endpoints, and precompute_online. | **No future-candidate gate.** These APIs serve current prediction requests or perform scheduled materialization. | **No adapter.** Keep feature freshness and materialization with Feast; no predictive producer is exposed. |
| **Apache Airflow** | DAG tasks and operators schedule data jobs; task callbacks observe state, while pre_execute runs immediately before an operator's execute method. | Operator pre_execute / task-level pre-execute hook; raising AirflowSkipException prevents execute. | **Yes, at task boundary.** A custom optional warm-up task can be skipped before execute, but the DAG/predictor must mark it speculative. | **Feasible task-level seam; no adapter now.** Test retries, task state, idempotency, and mandatory downstream dependencies before any integration. |
| **Snowflake** | Persisted query results are reused for exact eligible queries; warehouse data cache is populated by queries and dropped when a warehouse is suspended. | Query/session parameters and warehouse lifecycle APIs; no public cache-entry insertion or prewarm hook identified. | **No.** Running a query to populate the result cache is real query execution. | **No adapter.** Query cache and warehouse cache remain native. |
| **BigQuery** | Identical eligible queries can reuse temporary cached results; BI Engine automatically caches frequently queried data in memory. | Query job configuration, cache eligibility, BI Engine reservations and preferred-table settings. | **No.** The reviewed APIs configure cache behavior but do not accept a future candidate to warm before query execution. | **No adapter.** Preserve IAM and row/column-level security semantics; cache reuse can outlive a policy-tag role change for the documented cache window. |
| **Databricks** | Disk cache automatically stores remote Parquet/Delta files on local node storage after a read; Predictive I/O and predictive optimization are engine-managed. | Cluster/compute settings and Spark cache APIs. CACHE SELECT exists for supported Databricks Runtime contexts but is ignored on SQL warehouses and DBR 14.2+. | **No stable current candidate hook.** Automatic disk caching is populated by a real read; Predictive I/O is internal; the legacy CACHE SELECT command is not effective on current SQL warehouses/DBR 14.2+. | **No adapter.** Do not wrap ordinary reads or a deprecated/ignored cache command as predictive prefetch. |

## Platform-specific findings

### Apache Kafka

The consumer Fetch protocol names topic partitions and offsets, with min/max bytes and wait limits. Consumer configuration documents that fetch requests can be issued in parallel and that fetch size limits have progress exceptions. These controls are throughput/latency batching, not a future-data prediction API.

**Safety boundary:** a consumer poll is not a read-only cache warm. It participates in consumer position, group ownership, rebalances, offset commits, and at-least-once/exactly-once application behavior. A speculative consumer can steal partitions, advance offsets, duplicate downstream side effects, or change which instance owns a record.

**Decision:** no PrefetchGuard Kafka adapter. If a product needs speculative topic reads, it needs a separate consumer-group, offset, retention, dedupe, and ownership design; do not hide that under cache prefetch.

### Apache Flink

Async I/O is explicitly tied to input records. The operator bounds concurrent requests per parallel subtask, supports timeout and retry strategies, and provides ordered/unordered result emission. When capacity is exhausted, backpressure is applied. Ordered output can buffer later results behind a slow earlier request; retries increase required queue capacity and OOM risk.

**Safety boundary:** an AsyncFunction can decide not to issue an external lookup for the current record, but it does not receive a future candidate before the record enters the stream. The operator's checkpoint and ordering semantics must remain authoritative.

**Decision:** no predictive adapter. If a current-record lookup needs policy enforcement, keep it inside the Flink job's AsyncFunction and preserve checkpoint, retry, watermark, ordering, and capacity behavior.

### Apache Spark

Spark's cache/persist APIs mark a Dataset/RDD for storage, but materialization is lazy. A later action triggers computation and may scan all partitions or run a large query plan. Cache blocks are executor-managed and subject to storage levels and eviction.

**Safety boundary:** calling cache/persist is not proof that data has been loaded; triggering count/collect to force materialization is a real distributed job. A PrefetchGuard wrapper cannot safely promise bounded prefetch without a candidate-level partition plan, job budget, executor capacity, and cancellation model.

**Decision:** no adapter. Application-level materialization and job scheduling are the appropriate owners.

### Snowflake

Persisted query results are reused only when the query matches exactly and data, role privileges, session settings, and micro-partition state remain eligible. The documented result cache has a 24-hour retention period, subject to eligibility and token rules. Warehouse data cache is populated as queries process data and is dropped when the warehouse suspends.

**Safety boundary:** the result cache is reactive. Executing a query to populate it incurs actual compute and may be ineligible for reuse. Warehouse cache is managed by the service; there is no public candidate-level prewarm command in the reviewed docs.

**Decision:** no adapter. Do not execute user queries early to populate a cache without a separate workload, cost, privacy, and freshness decision.

### BigQuery

BigQuery writes eligible query results to temporary cached-result tables and attempts reuse for identical query text. Cache eligibility excludes several classes of queries and can be invalidated by table changes or streaming inserts. BI Engine automatically caches frequently queried data and accelerates queries without application changes.

**Security note:** the official cached-results documentation describes a case where cached results can remain accessible for up to the cache window after a user loses a policy-tag role; the cache does not necessarily invalidate on that permission change. Any future cache-aware integration must preserve the engine's exact IAM and fine-grained security semantics rather than infer authorization from a prior hit.

**Decision:** no adapter. There is no documented external candidate-level prewarm hook; query cache and BI Engine remain service-managed.

### Databricks

Disk cache automatically stores remote Parquet/Delta files on local node storage after a read and detects file changes to invalidate stale entries. Predictive I/O is an engine optimization for scans and writes on supported Photon compute; predictive optimization runs maintenance operations such as OPTIMIZE, VACUUM, and ANALYZE. The legacy CACHE SELECT syntax is ignored on SQL warehouses and Databricks Runtime 14.2+.

**Safety boundary:** automatic disk cache and Predictive I/O do not accept an external PrefetchGuard candidate. A command that is ignored in current compute contexts cannot be used as an integration contract.

**Decision:** no adapter. Keep cache warming and predictive I/O within Databricks; do not create a wrapper around ordinary reads or ignored CACHE SELECT statements.

## Application delivery and CDN evidence matrix

| Surface | Documented capability | Supported pre-execution seam | Candidate can be denied before network/cache work? | Disposition |
|---|---|---|---|---|
| **Browser Speculation Rules API** | A page can declare future navigation prefetch or prerender rules; rules can be injected into server-rendered HTML or dynamically added by the application. Browser eagerness and resource limits govern execution. | Server/edge HTML generation or application code that emits/removes a speculation rule or candidate link class. | **Yes, for PrefetchGuard-owned rules.** Deny means the page emits no rule; the browser may still ignore or cancel an allowed rule. | **Conditional application-level candidate; no adapter now.** Start with same-origin document prefetch and conservative/moderate eagerness; prerender has higher side-effect and resource risk. |
| **NGINX proxy cache** | proxy_cache_background_update refreshes an expired object in the background while a stale response is served; proxy_cache_lock deduplicates concurrent fills. | NGINX request processing and an external worker that sends a dedicated warm request. | **Only before a synthetic warm request is sent.** Background update is triggered by an actual stale request, not an external future candidate. | **No native prefetch adapter.** A guarded synthetic request is an application pattern, not a distinct NGINX prefetch API. |
| **Varnish** | VCL exposes request and backend-fetch hooks; a cache miss proceeds through vcl_recv and vcl_backend_fetch before the backend request. | VCL can recognize a dedicated warm endpoint and return synth/deny before backend fetch; an external predictor can issue a synthetic GET. | **Yes, for a dedicated warm endpoint.** The VCL gate can stop the backend fetch before origin I/O. | **Feasible self-hosted edge pattern; no adapter now.** It is still an ordinary HTTP request and must be safe, cacheable, authenticated, and idempotent. |
| **Cloudflare Workers Cache API** | A Worker can fetch a response and store it with cache.put; cache.match reads only the Worker cache. The cache is private to the Worker and local to the data center where the Worker executes. | Worker code that validates a candidate before fetch and before cache.put. | **Yes, inside the Worker.** The Worker can deny before origin fetch; cache.put alone occurs after a response already exists. | **Vendor-specific candidate; no generic CDN adapter.** Requires a Worker-owned endpoint, per-PoP semantics, cache-key safety, and explicit cost/security controls. |

### Browser and edge findings

**Browser Speculation Rules.** The browser can prefetch a future document or prerender a future page based on rules embedded in the current page. The application or server can choose which URLs appear in the rules before the response is delivered. This is a real pre-execution gate for rules owned by the application, but it does not guarantee execution: the browser applies eagerness, concurrency, memory, privacy, and resource limits. Prefetch generally loads the document only; prerender can execute page scripts and therefore has a much larger side-effect surface. A GET URL that logs out, mutates state, consumes a one-time token, or performs a costly action must never be speculated. Start with same-origin, cacheable, read-only destinations and conservative eagerness. Track rule emission separately from browser execution, activation, and actual navigation usefulness.

**NGINX.** proxy_cache_background_update is reactive: a request encounters an expired object, NGINX serves stale content when configured and starts a background subrequest to refresh it. proxy_cache_lock limits duplicate fills for the same key. Neither feature accepts a future candidate. An external worker can issue a synthetic GET to warm an object, but that is an ordinary request and must be gated before it is sent; it can still consume origin capacity and may trigger unsafe application behavior if GET is not side-effect free.

**Varnish.** VCL provides a request hook and a backend-fetch hook. A dedicated authenticated warm endpoint can be recognized in VCL and denied before the backend fetch; when allowed, it is still an ordinary HTTP fetch that populates the cache. This is a viable self-hosted composition pattern, not a native predictive scheduler. It needs a cache key that includes all authorization/representation dimensions, bounded response size, TTL, and a deny-by-default rule for non-allow-listed paths.

**Cloudflare Workers.** Workers Cache API exposes cache.put(request, response) and cache.match(request). The Cache API documentation notes that cache.put is local to the data center where the Worker runs, and the Worker cache is private to that Worker. A Worker can gate a candidate before origin fetch and cache.put, but a cache.put call by itself is not a prefetch because it requires a response that has already been obtained. This is vendor-specific and cannot be generalized to all CDN providers.

## Cross-platform failure modes

| Risk | Kafka / Flink | Spark / warehouses | Required control |
|---|---|---|---|
| Offset or checkpoint corruption | Speculative consumption can alter group offsets; Flink lookups interact with checkpoints and watermarks. | Not applicable in the same form, but materialization jobs can duplicate compute. | No speculative consumer; preserve group and checkpoint ownership; idempotent downstream effects. |
| Backpressure and memory growth | Fetch buffers and Flink async queues can grow; Flink capacity is per parallel subtask and retry adds queue pressure. | Spark cache consumes executor storage; warehouse caches consume service-managed capacity. | Hard per-tenant and per-job budgets; capacity-aware deny; bounded retries; monitor backpressure and OOM. |
| Stale data | Consumer lag and event-time watermarks affect freshness. | Query caches and materialized results depend on data versions, table refresh, micro-partitions, and access policy. | Candidate includes source watermark/snapshot/version; revalidate before use; invalidate on writes/refresh/permission changes. |
| Duplicate work | Consumer retries/rebalances and Flink async retry can repeat lookups or side effects. | Repeated Spark actions or query warm-up jobs duplicate compute and cost. | Idempotency keys, dedupe, retry budgets, and explicit unknown completion. |
| Security scope | Consumer ACLs, group IDs, and topic permissions. | Warehouse roles, row/column security, policy tags, service principals. | Preserve source identity and access context; never reuse cached output across unauthorized scopes. |
| Cost and resource interference | Broker network and downstream service load. | Spark cluster CPU/memory, warehouse credits, BI Engine reservation, storage I/O. | Speculative budget separate from mandatory work; kill switch; P95/P99 latency and cost regression gates. |

## Go / no-go

| Candidate | Decision | Narrow next step only if a real product use case appears |
|---|---|---|
| Kafka | **No-go** | Separate architecture issue for a dedicated speculative consumer only if offset ownership, replay, dedupe, and downstream idempotency are specified. |
| Flink | **No-go for predictive adapter** | A current-record policy wrapper may be implemented inside a Flink job, not as a PrefetchGuard framework adapter. |
| Spark | **No-go** | Revisit only with a bounded partition-level candidate API and a job-budget/eviction contract; cache() alone is insufficient. |
| Snowflake | **No-go** | Revisit only if a public candidate-level warm API appears; do not run user queries early just to populate result cache. |
| BigQuery | **No-go** | Revisit only if a supported external prewarm API exists and cached-result security behavior can be proven under role/policy changes. |
| Databricks | **No-go** | Revisit only if a public external candidate hook is documented; current automatic disk cache/Predictive I/O are engine-owned. |
| Feast | **No-go for predictive adapter** | Online retrieval is for current prediction requests; materialization and precomputed vectors are feature-store lifecycle work. | Keep freshness/materialization in Feast; only reconsider if a future-candidate API is documented. |
| Airflow | **Feasible task-level seam; no adapter now** | pre_execute can skip a task before execute, but it does not generate candidates. | If product demand exists, prototype a custom optional warm-up operator with stable candidate IDs, retry/idempotency, and mandatory-DAG-branch tests. |
| Browser Speculation Rules | **Conditional application-level candidate** | Server/edge can gate rule emission before browser prefetch/prerender. | Prototype only for same-origin, read-only, cacheable URLs; measure emitted, fetched, activated, canceled, and useful outcomes separately. |
| NGINX | **No native prefetch adapter** | Background update is triggered by a stale request; synthetic warm requests are ordinary HTTP requests. | Only revisit with an authenticated warm endpoint and safe GET semantics. |
| Varnish | **Feasible self-hosted edge pattern; no adapter now** | VCL can gate a dedicated warm request before backend fetch. | Prototype only with authenticated allow-listed paths, bounded response size/TTL, cache-key safety, and origin budget. |
| Cloudflare Workers | **Vendor-specific candidate; no generic adapter** | Worker can gate before fetch and cache.put; cache is Worker/private and data-center local. | Separate product decision and Worker test harness required; do not generalize to all CDNs. |

## Test design if the scope changes

Any future candidate must demonstrate:

1. A trusted predictor emits a future data-resource candidate before any fetch, query, cache fill, or job starts.
2. The integration uses a supported, version-pinned public API; no private scheduler, consumer, executor, or warehouse internals.
3. Deny/defer/missing facts/malformed metadata/evaluator failure results in zero fetches, queries, jobs, or cache-population commands.
4. Allow invokes the operation once, with bounded partitions/bytes/rows/time/cost.
5. Freshness is tied to source offsets, watermarks, table snapshot/version, schema, and security policy.
6. Retry, rebalance, checkpoint restore, cancellation, duplicate delivery, and concurrent candidates preserve exactly-once or explicitly documented at-least-once semantics.
7. Mandatory stream processing and warehouse workloads continue when speculative work is denied.
8. Telemetry separates predicted, admitted, fetched, cached, reused, evicted, and actually useful outcomes without exporting raw records or query parameters.
9. For Browser Speculation Rules, deny emits no PrefetchGuard-owned rule; allow emits only same-origin, read-only, cacheable URLs at a bounded eagerness. Verify browser fetch, cancellation, prerender activation, and ensure state-changing GET endpoints are excluded.
10. For NGINX/Varnish, use a dedicated authenticated warm endpoint. Assert deny causes zero synthetic requests and zero origin fetches; verify Varnish VCL can deny before backend fetch and do not confuse NGINX stale-request background updates with predictive warming.
11. For Cloudflare Workers, assert deny occurs before both origin fetch and cache.put; verify GET-only semantics, cache-key dimensions, cache-tag preservation, per-data-center locality, and that no global cache warm is claimed.
12. For Airflow, assert pre_execute can skip an explicitly optional warm-up task before execute, while mandatory downstream tasks and unrelated DAG branches continue; exercise retry, task-state, and idempotency behavior.
13. For Feast, keep get_online_features and materialization tests as current-request/batch lifecycle tests; do not label them predictive prefetch without a separate future-candidate producer.

## Sources

Primary upstream documentation inspected:

- [Kafka 4.1 consumer configs](https://kafka.apache.org/41/configuration/consumer-configs/) and [Fetch protocol](https://kafka.apache.org/protocol/) — partition/offset fetch and batch limits.
- [Flink Async I/O](https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/datastream/operators/asyncio/) and [Table async lookup configuration](https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/table/config/) — capacity, timeout, retry, ordering, and backpressure.
- [Spark 4.3.0 SQL performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html) — cache/persist and materialization behavior.
- [Snowflake persisted query results](https://docs.snowflake.com/en/user-guide/querying-persisted-results) and [warehouse caching](https://docs.snowflake.com/en/user-guide/warehouses-considerations) — eligibility, retention, and warehouse cache lifecycle.
- [BigQuery cached query results](https://docs.cloud.google.com/bigquery/docs/cached-results) and [BI Engine](https://docs.cloud.google.com/bigquery/docs/bi-engine-intro) — query result reuse and automatic in-memory acceleration.
- [Databricks CACHE SELECT](https://docs.databricks.com/aws/en/sql/language-manual/delta-cache), [disk cache](https://docs.databricks.com/aws/en/optimizations/disk-cache), and [optimization recommendations](https://docs.databricks.com/aws/en/optimizations/) — legacy command behavior, automatic disk cache, Predictive I/O, and predictive optimization.
- [Feast feature-store overview](https://docs.feast.dev/getting-started/components/overview), [feature views](https://docs.feast.dev/getting-started/concepts/feature-view), [online feature server API](https://github.com/feast-dev/feast/blob/master/docs/reference/feature-servers/python-feature-server.md), and [online server performance tuning](https://github.com/feast-dev/feast/blob/master/docs/how-to-guides/online-server-performance-tuning.md) — current online retrieval, materialization, and precomputed feature-vector boundaries.
- [Airflow 3.4.0 operator pre/post execute](https://airflow.apache.org/docs/apache-airflow/stable/concepts/operators.html) and [callbacks](https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/logging-monitoring/callbacks.html) — task-level pre_execute and skip semantics.
- [Chrome Speculation Rules implementation guide](https://developer.chrome.com/docs/web-platform/implementing-speculation-rules), [prerender limits](https://developer.chrome.com/docs/web-platform/prerender-pages), and [debugging speculation rules](https://developer.chrome.com/docs/devtools/application/debugging-speculation-rules) — application-controlled prefetch/prerender rule emission, browser limits, and observability.
- [NGINX proxy cache module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — background update is stale-request driven; proxy_cache_lock coordinates fills.
- [Varnish VCL hooks](https://docs.varnish-software.com/book/vcl/hooks-subroutines-and-built-in-vcl/) — request and backend-fetch hooks before origin fetch.
- [Cloudflare Workers Cache API](https://developers.cloudflare.com/workers/runtime-apis/cache/) and [Workers Cache](https://developers.cloudflare.com/workers/cache/) — cache.put/cache.match semantics and Worker-local cache scope.

## Limitations

This is a documentation assessment, not an installation, integration, benchmark, cost analysis, or security audit. No cluster, warehouse, connector, stream, or paid service was provisioned. The version references in the links are documentation anchors only, not PrefetchGuard compatibility claims. Reassess the exact service tier, engine release, and API before any implementation.
