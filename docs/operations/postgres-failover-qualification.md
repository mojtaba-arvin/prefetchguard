# PostgreSQL primary failover qualification protocol

**Status:** operator/CI protocol; no failover result is claimed by this document.  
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
