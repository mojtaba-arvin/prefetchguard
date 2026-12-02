# PostgreSQL primary failover qualification protocol

**Status:** partial synthetic CI evidence recorded; full failover qualification is not complete.  
**Issue:** #262  
**Related:** #241, #261, #263, #267

## Purpose and safety boundary

This protocol qualifies the optional PostgreSQL collector profile as a single-region, single-writer deployment with at least two collector replicas. It is not a production deployment recipe and does not establish an SLA, availability percentage, zero data loss, RPO/RTO, or general production readiness.

Run only in an isolated disposable environment with synthetic decision records. Never use production customer data, credentials, prompts, documents, embeddings, or MCP arguments/results. Pin every image by immutable digest in the run manifest; a floating tag is not reproducible.

## Required topology

- One PostgreSQL 16 primary and one streaming standby, with a documented promotion mechanism.
- Two independently started collector API processes/containers using the same PostgreSQL event store and shared PostgreSQL grant/revocation registry.
- Separate non-superuser migration and runtime roles; neither runtime role may have SUPERUSER or BYPASSRLS.
- A test-only connection endpoint/proxy that can be redirected to the promoted primary without changing tenant/event identifiers.
- Bounded per-replica connection pools and an explicit deployment-wide connection budget: replica_count × (event_pool_size + grant_pool_size) + migration/monitoring reserve.
- Health/readiness probes and graceful termination enabled for both API replicas.

Do not use a shared SQLite volume. Keep the existing SQLite profile as the local-first default.

## Preflight manifest

Record before each run:

- source commit SHA and clean/dirty state;
- PostgreSQL, collector, proxy, and promotion-controller image digests;
- primary/standby topology, replication mode, synchronous/asynchronous settings, and promotion command;
- runtime and migration role attributes (never passwords or DSNs);
- pool sizes, pool wait limits, statement/connect timeouts, retry limits, and admission limits;
- tenant count, event-ID generation seed, batch size, request rate, concurrency, and run duration;
- host CPU/memory limits, storage class, network topology, clock source, and timestamps;
- test case ID, start/end UTC time, expected outcome, observed outcome, and raw artifact checksums.

## Test protocol

Run each case at least three times from a fresh database snapshot. Preserve failed and inconclusive runs; do not silently rerun only failures or discard outliers.

1. **Baseline / two replicas:** concurrently write and read disjoint and shared tenant workloads through both replicas. Verify tenant isolation, event idempotency, and bounded connection/pool occupancy.
2. **Primary restart:** terminate the primary without stopping either API replica. Record failed requests, readiness, promotion time, client recovery, and acknowledged event IDs.
3. **Promotion:** promote the standby using the documented controller/procedure, redirect the test endpoint, and verify both replicas recover without process restart where supported. Record any manual intervention.
4. **Network partition:** isolate the old primary from the replicas and promotion controller. Verify there is never more than one writable primary; record fencing and split-brain prevention behavior. If fencing cannot be demonstrated, stop and mark no-go.
5. **Ambiguous commit:** interrupt the client connection after the server may have committed but before the response is observed. Retry with the exact same tenant ID and event ID. Verify one logical row exists and conflicting content under the same ID is rejected.
6. **Pool exhaustion / slow query:** hold connections and inject bounded query delay. Verify waiters, timeouts, memory, and retry behavior remain within configured limits; no unbounded queue or connection growth is allowed.
7. **Replica restart / drain:** restart one API replica during writes while the other remains available. Verify graceful shutdown, connection release, readiness transitions, and recovery.
8. **Recovery and reconciliation:** compare acknowledged IDs against primary and promoted standby contents; record missing, duplicated, and uncertain writes. Run tenant-scoped counts, deterministic sample reads, and database integrity checks.
9. **Repeat run:** restore the exact initial snapshot and repeat the same workload and fault schedule. Do not combine observations across differing configurations.

## Current CI evidence and deviations — 2026-12-02

[PR #279](https://github.com/mojtaba-arvin/prefetchguard/pull/279) merged as `f4f61f5d43890415e565fc2c525429f85e2a1a5c` from exact head `e2f206343845cc8f81109ef54aeac4b148d07ddb`. The [Collector PostgreSQL Conformance workflow](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/46955976736) passed three fresh, sequential attempts using independent disposable PostgreSQL volumes. The reports are partial qualification evidence, not a production failover certification.

| Protocol case | Current CI evidence |
|---|---|
| Baseline / two replicas | Passed: two independent storage clients and two ASGI processes share the promoted PostgreSQL store and grant/revocation registry; tenant-scoped result sets and cross-replica write/read are checked |
| Primary restart | Partial: abrupt primary loss is tested; old-primary restart, rewind, and rejoin are not |
| Promotion | Passed as a manual test procedure: standby promotion and recovery are exercised; no managed promotion controller is qualified |
| Network partition / stale standby | Partial: Docker-network isolation of the standby and old primary is tested; while isolated, the standby is asserted to remain in recovery and not expose the primary-only acknowledged write. The API read path remains pinned to the primary. Old-primary fencing is manual; no client-to-database TCP partition or automated fencing controller |
| Ambiguous commit | Passed: a local TCP proxy drops PostgreSQL's post-commit `ReadyForQuery`; the client observes a connection error, retry is idempotent, and exactly one logical event remains |
| Concurrent writes | Passed: four simultaneous duplicate writes across two storage clients produce one insert, three idempotent duplicates, and exactly one logical row |
| Primary outage | Passed: the stopped primary returns a bounded storage error; retrying the same event ID on the promoted standby commits exactly once |
| Pool exhaustion / slow query | Passed: bounded pool timeout and lock-contention statement timeout are exercised |
| Replica restart / drain | Passed: one ASGI process is gracefully terminated and restarted while its peer remains available |
| Recovery / reconciliation | Passed for the synthetic acknowledged event set, idempotent retry, conflicting event ID, and persisted-state recovery |
| Repeat run | Passed: three fresh attempts, each with disposable database volumes and separate raw reports |

The reports separate normal storage-operation and injected-fault latency summaries and include API p50/p95/p99 latency, replication catch-up and failover-recovery durations, PostgreSQL connection counts, event-store pool statistics, PostgreSQL container CPU/memory/PID samples, ASGI RSS/CPU ticks, and harness CPU/RSS. The stale-standby case confirms that a lagging standby does not observe an acknowledged primary-only write during isolation and that the API read-after-write contract stays on the primary. These are small CI samples and are not representative capacity or soak evidence.

Remaining out of scope for this CI result: multi-host failure domains, automated fencing and old-primary rejoin, broad client-to-database/WAN partition beyond the local commit-ack proxy, external IdP trust/key rotation, managed failover, PITR/restore, target-filesystem behavior, and deployment-owned sustained capacity/soak. No zero-data-loss, RPO/RTO, SLA, HA, or production-readiness claim is supported.

## Required measurements

Retain raw time series and event-level outcomes for:

- attempted, acknowledged, rejected, timed-out, and retried requests;
- unique logical events and duplicate/conflicting event IDs;
- p50/p95/p99 request latency and outage/interruption windows;
- promotion and recovery duration, including manual steps;
- acknowledged-write loss/uncertainty boundary and replica lag;
- CPU, cgroup memory, process RSS (separately labelled), storage I/O;
- per-replica pool size, checked-out connections, waiters, timeouts, and database connection count;
- readiness/liveness transitions and all error classes.

Never infer zero data loss from a test that did not observe the commit/acknowledgement boundary. Report the observed data-loss/interruption boundary, including negative and inconclusive outcomes.

## Stop / no-go conditions

Stop the run and record no-go if split-brain or concurrent writers cannot be ruled out, tenant isolation fails, a runtime role can bypass RLS, retries create duplicate logical events, resource limits are exceeded without bounded failure, or the test environment differs materially from the manifest.

## Evidence bundle and acceptance

Store sanitized raw output, topology/configuration (without secrets), exact commands, image digests, commit SHA, checksums, analysis version, and a concise report. The report must distinguish measured observations from test fixtures and must state sample counts, repetitions, exclusions, uncertainty, and limitations.

Issue #262 can close only after the topology and promotion procedure are reproducible, both collector replicas pass the fault cases, tenant isolation and idempotency remain intact, and the measured recovery/durability boundaries are reported. This protocol alone is preparation, not completion evidence.


## Concurrent outage and stale-standby follow-up — 2026-12-02

The original PR #279 drill was extended without replacing its raw evidence:

- [PR #282](https://github.com/mojtaba-arvin/prefetchguard/pull/282) adds four concurrent duplicate writes across two independent storage clients (one insert, three idempotent duplicates, one logical row) and verifies bounded failure during primary outage followed by same-ID retry after promotion. Exact-head CI and all three fresh conformance attempts passed.
- [PR #285](https://github.com/mojtaba-arvin/prefetchguard/pull/285) adds an explicit stale-standby check during network isolation. The standby remains in recovery and does not expose a primary-only acknowledged write; the collector API's read-after-write contract remains pinned to the primary. Exact-head CI and all three fresh conformance attempts passed.

The [PR #285 Collector PostgreSQL Conformance run](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/46968581242) retained artifact 15653267764 with three fresh attempt reports. Each report records `result: passed` and 18 passing cases. Exact source SHA: `5ccd529066c0ec547d1d5033796e8c3031f900bc`; merged commit: `1e31e9924a9aef62bbd304c7d04849466960ad0e`.

The repository-owned #262 acceptance scope is complete: pinned disposable PostgreSQL primary/standby topology, two ASGI replicas sharing event and grant state, tenant isolation, concurrent idempotency, actual local post-commit acknowledgement loss, primary/standby network isolation, stale-standby visibility, manual fencing/promotion, pool/slow-query bounds, outage retry, graceful drain/restart, measured synthetic resource/latency/connection/pool reports, and three repeat attempts.

**Deployment qualification remains separate:** this does not prove automated fencing or old-primary rewind/rejoin, broad client-to-database/WAN partition, managed failover/PITR, multi-host failure domains, target-filesystem behavior, or deployment-owned capacity/soak. Those are tracked in #283, #272, and #276 and require written operator approval. No zero-data-loss, RPO/RTO, SLA, availability percentage, or production-readiness claim is made.
