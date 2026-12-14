# Database, cache, and search-engine prefetch assessment

**Scope:** research-only assessment for issue [#418](https://github.com/mojtaba-arvin/prefetchguard/issues/418), under ecosystem roadmap [#414](https://github.com/mojtaba-arvin/prefetchguard/issues/414).  
**Evidence cut-off:** 2026-12-14.  
**Evidence class:** official documentation and upstream source inspection only. No database or cache engine was installed or benchmarked. No adapter is implemented or proposed for immediate delivery.

## Executive decision

Do not treat an ordinary query, cache hit, read-ahead heuristic, cache metric, or client-side cache-aside read as predictive prefetch.

Two systems expose explicit, supported prewarm operations that an external predictor could call through a guarded client boundary:

1. **PostgreSQL pg_prewarm** — relation and block-range API with OS-prefetch, synchronous-read, and PostgreSQL-buffer modes. This is the strongest candidate because the candidate can name a relation and block interval. It remains a coarse page-warming operation with no special cache retention or per-candidate usefulness attribution.
2. **ClickHouse SYSTEM PREWARM MARK CACHE** — explicit table-level mark-cache prewarm, plus automatic mark prewarming on data-part changes. This is a narrower candidate: it warms index marks for a table, not arbitrary query results or data blocks, and it has no documented per-candidate server policy hook.

All other assessed systems primarily expose internal read-ahead, startup restoration, reactive object caching, query-result caches, or cache configuration/metrics. Those do not establish an externally generated candidate and a supported server-side pre-execution decision hook.

**No adapter issue is recommended now.** A client wrapper around the two explicit prewarm commands is technically enforceable only if all relevant invocations are routed through that wrapper. A real product use case, candidate producer, resource budget, and test environment are still required.

## Taxonomy

| Category | Predicted resource | Typical trigger | What would count as PrefetchGuard-compatible |
|---|---|---|---|
| Page/block prefetch | Database relation pages, index pages, storage blocks | A future access is predicted before the query reads the pages | A stable candidate identifies relation/index and bounded block range; a supported prewarm call can be denied before I/O. |
| Query-result cache warming | Result for a deterministic query | A query is executed early to populate a result cache | A predictor supplies a bounded query candidate and a documented cache-warm API exists; executing the query itself is not automatically a warm API. |
| Object-cache warming | Redis/Dragonfly keys or application objects | A sync worker or predictor loads values before a request | A trusted producer supplies key/value references and freshness/tenant scope; the cache write can be denied before memory/network work. |
| Search-segment/index warming | Search-engine shard, segment, mark, or index structures | Server warms internal structures after data-part changes or query execution | A public table/index-level warm operation can be gated before it runs; internal cache metrics alone do not qualify. |

## Candidate matrix

| System | Documented prefetch/warming behavior | Supported external boundary | Candidate can be denied before I/O/cache population? | Disposition |
|---|---|---|---|---|
| **PostgreSQL** | pg_prewarm explicitly warms a relation or bounded block range using OS prefetch, synchronous read, or shared-buffer load. Autoprewarm restores previously resident blocks after restart. | SQL function pg_prewarm(regclass, mode, fork, first_block, last_block). A client-side SQL wrapper can authorize the function call before it is sent. | **Yes, at the guarded client call boundary.** If the wrapper is bypassed, there is no universal server-side policy hook in the documented API. | **Conditional candidate #1; no adapter now.** Strongest explicit page/block contract, but capacity and usefulness attribution remain weak. |
| **MySQL / InnoDB** | Linear and random read-ahead infer future pages from pages already accessed. Buffer-pool dump/load restores the previously cached working set at restart or on demand. | Global system variables and administrative dump/load operations; no documented per-candidate page-range admission hook. | **No external candidate gate identified.** The server's read-ahead is internal; buffer-pool restore replays a saved page list rather than accepting a new prediction. | **No adapter.** Do not wrap SQL queries or change global read-ahead thresholds and call it predictive prefetch. |
| **ClickHouse** | Mark-cache prewarm fills index-mark cache for MergeTree data parts; a system command can prewarm a table. Mark prewarming also occurs after part insert/merge/fetch. Query cache is populated by ordinary SELECT execution. | SYSTEM PREWARM MARK CACHE table is a documented explicit command; a client-side command wrapper can gate it. The table-level command does not expose a per-block candidate list. | **Yes, at the guarded command boundary, but only table-level.** No general server-side per-candidate policy hook was identified. | **Conditional candidate #2; no adapter now.** Narrow index-mark warming only; not query-result warming or general page prefetch. |
| **MongoDB** | WiredTiger manages an internal cache and the operating system maintains filesystem cache. Cache capacity and eviction statistics are configurable/observable. | Server configuration and status APIs; no public per-collection/page prewarm operation identified. | **No external candidate gate identified.** Cache tuning and status inspection do not accept a predicted resource candidate. | **No adapter.** Internal cache ownership stays with WiredTiger and the OS. |
| **Redis** | Redis supports application-level prefetch-cache patterns that bulk-load a working set and keep it current through a sync/CDC worker. CLIENT TRACKING provides invalidation for client-side caches. | Ordinary commands such as bulk writes and CLIENT TRACKING; no distinct server-side predicted-key warm hook. | **Only if an application chooses to guard its own bulk writes.** This is a cache synchronization pipeline, not a server pre-execution decision point for predicted reads. | **No adapter.** Treat reference-data synchronization and client-side caching as application architecture, not a Redis predictive-prefetch plugin. |
| **Dragonfly** | Redis-compatible object cache with an adaptive eviction algorithm and max-memory behavior. | Redis-compatible client commands and server configuration; no supported external prewarm API identified. | **No distinct candidate hook identified.** A client GET/SET is an ordinary cache operation. | **No adapter.** Do not duplicate Redis client middleware without a distinct supported contract. |
| **Elasticsearch** | Shard request cache stores eligible query results after search execution; it is automatically invalidated on shard refresh/mapping changes. | Search request options and cache settings; no public API to insert an arbitrary predicted result into the request cache. | **No.** Running a search early is a real query, not a separate warm operation. | **No adapter.** A query proxy would be admission middleware, not cache warming. |
| **OpenSearch** | Index request cache and query cache store results/data for eligible queries; refresh and cache eviction govern validity. | Search request cache settings, cache clear/stats APIs; no documented external candidate insertion or prewarm hook. | **No.** Query execution populates caches reactively. | **No adapter.** Cache stats and invalidation APIs are observability/administration, not predictive prefetch. |

## Positive candidates and exact enforcement limits

### PostgreSQL — pg_prewarm

The PostgreSQL 18 documentation defines pg_prewarm with a relation, fork, first block, last block, and mode. The modes have materially different semantics:

- **prefetch** issues asynchronous OS prefetch requests where supported; it does not wait for completion.
- **read** reads the selected blocks synchronously into the operating-system cache.
- **buffer** reads the selected blocks into PostgreSQL shared buffers.

The function returns the number of blocks prewarmed. The documentation warns that warming more blocks than the cache can hold can evict lower-numbered or other useful blocks, and prewarmed pages receive no special protection from later eviction. Autoprewarm records the previous shared-buffer contents for restoration after restart; it is not an external predictor interface.

**Enforcement boundary:** a client library or service that exclusively owns pg_prewarm calls can evaluate a candidate before issuing the SQL function. Deny/defer means the function is never sent. This does not protect against direct SQL from other clients, privileged administrative sessions, or server-side autoprewarm.

**Candidate contract required:** database identity, tenant/security scope, immutable relation identity, fork, bounded block range, mode, maximum bytes/blocks, TTL, and predictor provenance. A table name alone is not a stable relation identity across DDL, rename, drop/recreate, or schema migration.

**Outcome limitation:** the return count indicates blocks processed, not that they remained resident or were later used. pg_buffercache and pg_stat_io can provide snapshots/counters, but they do not automatically attribute a later cache hit or saved query latency to one PrefetchGuard candidate.

### ClickHouse — mark-cache prewarm

ClickHouse 24.11 introduced mark-cache prewarming with the mark_cache_prewarm_ratio setting and SYSTEM PREWARM MARK CACHE table command. The server also eagerly warms marks after insert, merge, or fetch of data parts, up to the configured cache-fill ratio. The current source shows that prewarm selects recent data parts and fills the configured cache classes.

This is not the same as warming a query result. The mark cache stores index marks used to locate data ranges in MergeTree parts; the query cache stores deterministic query results after query execution. A query-cache hit is an outcome of an earlier query, not proof of predictive prefetch.

**Enforcement boundary:** a service that owns the explicit SYSTEM PREWARM MARK CACHE command can evaluate a table-level candidate before sending the command. This is a coarse gate; the command does not expose a caller-supplied list of predicted blocks or a per-tenant reservation.

**Outcome limitation:** mark-cache occupancy and query metrics can show cache behavior, but the inspected public contract does not provide a stable candidate ID that ties one prewarm command to later saved query I/O or latency.

## Server-side versus client-side boundaries

| Boundary | Examples | What PrefetchGuard can enforce | What it cannot claim |
|---|---|---|---|
| Client-side command wrapper | Guarded PostgreSQL pg_prewarm or ClickHouse SYSTEM PREWARM MARK CACHE call | Prevents that wrapper from issuing the explicit prewarm operation on deny/defer. | Does not intercept other clients, server background workers, automatic read-ahead, or administrative bypasses. |
| Server-internal heuristic | InnoDB read-ahead; WiredTiger cache eviction; ClickHouse automatic part warming | No reliable external candidate decision without a documented server hook. | Cannot claim control over internal scheduling or cache admission. |
| Reactive cache API | Redis GET/SET; Elasticsearch/OpenSearch search; ClickHouse SELECT | Can guard an application call if the application explicitly labels it speculative. | Does not turn ordinary reads or query-result cache population into a separate prefetch API. |
| Observability/administration | Cache stats, clear-cache, buffer-pool status, pg_buffercache | Can measure aggregate cache state and detect pressure. | Cannot prove that one predicted candidate caused a hit or saved work. |

## Privacy, consistency, and operational risk

| Risk | PostgreSQL / ClickHouse | Other systems | Required control |
|---|---|---|---|
| Cache pollution and eviction | pg_prewarm can evict useful pages; ClickHouse mark-cache prewarm competes for server-global cache capacity. | MySQL read-ahead can load pages that are never used; Redis/Dragonfly can evict live keys; search caches consume bounded node memory. | Hard byte/page/entry budget, bounded candidate size, backpressure, TTL, and pressure-aware deny. |
| Stale candidate identity | Relation OIDs/relfilenodes change across DDL; ClickHouse parts are immutable and replaced by merges/mutations. | Search shard refresh, index changes, MongoDB collection/index changes, Redis key TTL/CDC lag. | Immutable resource identity, schema/index generation, invalidation events, and revalidation immediately before warming. |
| Tenant isolation | Shared buffer/mark caches are server-wide; database roles do not automatically create per-tenant cache partitions. | Redis ACL/key namespaces, MongoDB database/collection scope, search index/tenant filters. | Authenticated tenant context, namespaced candidate IDs, least privilege, and no cross-tenant reuse claims without engine-enforced isolation. |
| Consistency | Page warming does not make data immutable; relation DDL and concurrent writes can change the target. | Query-result caches need refresh/version invalidation; CDC-based Redis prefetch can lag the source of truth. | Warming must not change query semantics; query-result candidates require versioned inputs and strict invalidation. |
| Cancellation | OS prefetch and background cache fills may continue after the client disconnects. | Bulk Redis loads, buffer-pool restore, search queries, and cache rebuilds may continue after caller cancellation. | Bounded operation size, cancellable orchestration where supported, explicit unknown completion, and no assumption that cancellation reverses I/O. |
| Side effects and permissions | pg_prewarm and SYSTEM PREWARM are privileged resource-consuming operations. | Global buffer-pool variables, cache rebuilds, and search operations can affect all tenants. | Explicit allow-list of operations, scoped DB role, quotas, audit metadata, and rate limits. |
| Attribution | pg_prewarm reports blocks processed, not later usefulness; ClickHouse cache occupancy is aggregate. | Redis tracking reports invalidations, not predicted-usefulness; DB/search counters are often global or query-level. | Separate predicted, admitted, prewarmed, resident, hit, miss, evicted, and actually useful evidence. |

## Ranked shortlist and go/no-go

| Rank | Candidate | Decision | Why | Narrow follow-up only if product demand exists |
|---:|---|---|---|---|
| 1 | PostgreSQL pg_prewarm | **Conditional go for a client-side prototype; no adapter issue now** | Explicit relation/block-range prewarm function; a wrapper can deny before sending it. | Pin PostgreSQL 18 and an exact client driver; prove zero function calls/I/O on deny, bounded block ranges, relation identity across DDL, and later-use attribution in an isolated database. |
| 2 | ClickHouse mark-cache prewarm | **Conditional go for a table-level experiment; no adapter issue now** | Explicit SYSTEM PREWARM MARK CACHE command and documented cache-fill ratio; wrapper can gate command execution. | Pin an exact ClickHouse server/container version; prove deny sends no command, table-level memory bounds, merge/mutation invalidation, and measured mark-cache use after warming. |
| — | MySQL / InnoDB | **No-go for external adapter** | Read-ahead is internal and heuristic; buffer-pool load restores a prior snapshot, not an externally predicted page range. | Reopen only if a supported per-page prewarm API is documented. |
| — | Redis / Dragonfly | **No-go for server adapter** | Object-cache bulk prefill is application data synchronization; normal GET/SET and eviction are not a predictive server hook. | An application-owned reference-data sync workflow should remain outside PrefetchGuard unless a separate product requirement emerges. |
| — | MongoDB | **No-go for external adapter** | WiredTiger and filesystem caches are internally managed; public APIs expose sizing and stats, not predicted page prewarm. | Reopen only if a supported pre-execution cache-warming API is added. |
| — | Elasticsearch / OpenSearch | **No-go for external adapter** | Query/request caches are populated reactively by eligible queries and invalidated by refresh; no public cache-entry insertion API identified. | Reopen only if a supported search-segment warm API with candidate-level control appears. |

## Test design for a future explicit-prewarm prototype

A future PostgreSQL or ClickHouse prototype must demonstrate the enforcement boundary rather than merely report a cache hit:

1. Use a disposable local database/server and synthetic tables/parts; no customer data or shared production cache.
2. Generate a candidate from a deterministic external fixture with stable resource identity, bounded size, tenant scope, and provenance.
3. On deny, defer, missing facts, malformed candidate, timeout, or evaluator failure, assert the wrapper does not issue pg_prewarm or SYSTEM PREWARM MARK CACHE. Verify the operation counter and I/O/cache delta remain zero within an isolated test window.
4. On allow, assert exactly one explicit prewarm command with the approved range/table and resource budget.
5. Exercise cold cache, warm cache, partial range, oversized candidate, relation drop/recreate, schema migration, ClickHouse part merge/mutation, cache pressure, eviction, and cancellation.
6. Measure cache residency and subsequent query I/O/latency; distinguish prewarm completion from later reuse and from actual application usefulness.
7. Run concurrent candidates and prove quotas, idempotency, and tenant separation. Verify that mandatory queries continue when a speculative prewarm is denied.
8. Keep raw SQL literals, query parameters, row contents, and key values out of PrefetchGuard telemetry.

## Sources

Primary upstream documentation/source inspected:

- [PostgreSQL 18 pg_prewarm](https://www.postgresql.org/docs/current/pgprewarm.html) — explicit relation/block range and prefetch/read/buffer modes; warns about eviction and lack of special retention.
- [MySQL 8.4 InnoDB read-ahead](https://dev.mysql.com/doc/refman/8.4/en/innodb-performance-read_ahead.html), [buffer pool](https://dev.mysql.com/doc/refman/8.4/en/innodb-buffer-pool.html), and [buffer-pool save/restore](https://dev.mysql.com/doc/refman/8.4/en/innodb-preload-buffer-pool.html) — internal read-ahead and prior-state restoration.
- [ClickHouse 24.11 mark-cache prewarm release notes](https://clickhouse.com/blog/clickhouse-release-24-11), [current ServerSettings source](https://github.com/ClickHouse/ClickHouse/blob/master/src/Core/ServerSettings.cpp), and [MergeTree cache-prewarm source](https://github.com/ClickHouse/ClickHouse/blob/master/src/Storages/MergeTree/MergeTreeData.cpp) — table-level mark-cache warming and cache-fill ratios.
- [MongoDB WiredTiger storage engine](https://www.mongodb.com/docs/manual/core/wiredtiger/) and [configuration options](https://www.mongodb.com/docs/manual/reference/configuration-options/) — internal cache and filesystem-cache behavior, sizing and memory limits.
- [Redis prefetch-cache use case](https://redis.io/docs/latest/develop/use-cases/prefetch-cache/), [client-side caching](https://redis.io/docs/latest/develop/reference/client-side-caching/), and [CLIENT TRACKING](https://redis.io/docs/latest/commands/client-tracking/) — application-level bulk prefill and invalidation tracking.
- [Dragonfly upstream design](https://github.com/dragonflydb/dragonfly#design-decisions) — adaptive eviction/cache mode; no external candidate warm API identified.
- [Elasticsearch shard request cache](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/shard-request-cache) and [cache settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/shard-request-cache-settings) — reactive eligible-query result cache and invalidation.
- [OpenSearch request cache](https://docs.opensearch.org/latest/search-plugins/caching/request-cache/) and [cache overview](https://docs.opensearch.org/latest/search-plugins/caching/index/) — request/query caches, refresh invalidation and eviction.

## Limitations

This is a documentation/source assessment, not an installation, benchmark, load test, consistency audit, or security review. No database engine, client driver, plugin, or cache was installed or exercised. PostgreSQL 18, MySQL 8.4, and ClickHouse 24.11 are documentation anchors only, not PrefetchGuard compatibility claims. Reassess the exact engine release and public extension contract before any implementation.
