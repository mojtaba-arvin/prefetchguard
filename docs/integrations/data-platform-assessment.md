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
- **No new data-platform adapter is recommended.** Keep ingestion, CDC, stream processing, and warehouse maintenance in their native owners. Revisit only when a trusted external predictor and a supported pre-execution hook are demonstrated.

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

## Sources

Primary upstream documentation inspected:

- [Kafka 4.1 consumer configs](https://kafka.apache.org/41/configuration/consumer-configs/) and [Fetch protocol](https://kafka.apache.org/protocol/) — partition/offset fetch and batch limits.
- [Flink Async I/O](https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/datastream/operators/asyncio/) and [Table async lookup configuration](https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/table/config/) — capacity, timeout, retry, ordering, and backpressure.
- [Spark 4.3.0 SQL performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html) — cache/persist and materialization behavior.
- [Snowflake persisted query results](https://docs.snowflake.com/en/user-guide/querying-persisted-results) and [warehouse caching](https://docs.snowflake.com/en/user-guide/warehouses-considerations) — eligibility, retention, and warehouse cache lifecycle.
- [BigQuery cached query results](https://docs.cloud.google.com/bigquery/docs/cached-results) and [BI Engine](https://docs.cloud.google.com/bigquery/docs/bi-engine-intro) — query result reuse and automatic in-memory acceleration.
- [Databricks CACHE SELECT](https://docs.databricks.com/aws/en/sql/language-manual/delta-cache), [disk cache](https://docs.databricks.com/aws/en/optimizations/disk-cache), and [optimization recommendations](https://docs.databricks.com/aws/en/optimizations/) — legacy command behavior, automatic disk cache, Predictive I/O, and predictive optimization.

## Limitations

This is a documentation assessment, not an installation, integration, benchmark, cost analysis, or security audit. No cluster, warehouse, connector, stream, or paid service was provisioned. The version references in the links are documentation anchors only, not PrefetchGuard compatibility claims. Reassess the exact service tier, engine release, and API before any implementation.
