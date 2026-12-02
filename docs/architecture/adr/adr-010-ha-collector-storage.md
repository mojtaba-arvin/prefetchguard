# ADR-010: HA-capable collector storage architecture

**Status:** Proposed  
**Date:** 2026-12-01  
**Decision owner:** Repository maintainers  
**Issue:** #241  
**Related:** #189, #207, #211, ADR-002, ADR-005, ADR-007, ADR-008, ADR-009

## Context

The supported collector profile is one process, one node, and one local SQLite database. Its request admission limit, SQLite contention tests, and backup/restore drills improve the bounded local profile but do not provide multi-node coordination, failover, or high availability. Sharing one SQLite file over a network filesystem or mounting it read-write into multiple replicas is not an acceptable HA strategy.

The product must preserve its embedded-first behavior: SDK decisions and primary application requests cannot depend on the collector or its network path. The HA collector profile is therefore an optional service deployment, separate from the local SQLite profile.

## Proposed decision

Use **PostgreSQL as the first HA-capable storage target** for a stateless, horizontally replicated collector API, with a managed or operator-managed highly available PostgreSQL service providing durable primary/standby failover. Keep SQLite as the default local-first backend. Treat this as a target architecture, not a production-ready implementation; validate it with a prototype and failure tests before accepting the ADR or publishing availability claims.

### Required semantics

1. **Tenant isolation:** derive tenant identity from the authenticated server-side principal. Enforce it in application queries and mutations and, where supported, PostgreSQL row-level security (RLS). Use transaction-local tenant context; never rely on a persistent connection-level setting that can leak across pooled requests.
2. **Idempotency:** enforce a database unique constraint on `(tenant_id, event_id)`. A retry after an ambiguous client timeout must not create a second logical event. Conflicting reuse of an event ID with different content must fail deterministically.
3. **Atomicity:** each accepted event's insert and associated minimized audit metadata must commit in one transaction. Batch semantics must explicitly report per-event acceptance/rejection; a failed later event must not imply rollback of earlier committed events.
4. **Consistency:** the initial profile is single-region, single-writer PostgreSQL with synchronous transaction commit. Read-after-write queries go to the primary unless a future contract explicitly permits replica lag. Asynchronous read replicas are optional read scaling only and must not serve authorization or immediate post-write decisions.
5. **Stateless API replicas:** no in-memory state may be authoritative for tenant grants, revocation, idempotency, or event persistence. Bound per-replica concurrency and database pools; define a deployment-wide connection budget before increasing replica count.
6. **Failover:** database failover may interrupt in-flight requests. Clients receive bounded retryable errors; event IDs preserve idempotency. The collector does not promise zero interruption or zero data loss until the database durability/failover configuration is measured.
7. **Backpressure:** use bounded request admission, bounded connection pools, request/batch limits, and explicit overload responses. Do not add an unbounded in-process queue. Health and readiness must distinguish process liveness from database readiness.
8. **Migration:** preserve the existing `TenantEventStore` contract and local SQLite behavior. Define an explicit, checksummed, tenant-preserving migration/export/import path; do not silently switch existing deployments to a remote database.

## Alternatives considered

| Option | Strengths | Trade-offs / reasons not selected as the first target |
|---|---|---|
| PostgreSQL HA primary/standby | Mature transactional semantics, unique constraints, row-level security, broad managed-service availability, familiar operational tooling, and a straightforward mapping from the current relational event store | Single-writer region is the initial consistency boundary; connection management, failover behavior, migrations, backup/PITR, and RLS pool hygiene still require implementation and tests |
| Distributed SQL (for example CockroachDB) | Built-in replication and multi-node consensus; potential multi-region placement and strong consistency | Additional operational and compatibility complexity; transaction retries/serialization errors and latency semantics need dedicated adapter handling; no current conformance evidence for this repository |
| Shared SQLite / network filesystem | Minimal code and operational changes | Rejected: filesystem locking, multi-host failure behavior, and split-brain semantics are not established; it is not a supported HA architecture |
| Queue plus object storage | Useful for asynchronous archival and downstream analytics | Not a direct replacement for the collector's synchronous tenant-scoped query/idempotency contract; adds eventual-consistency and replay semantics and should be evaluated as an adjunct, not the primary event store |

## Failure and security model

The prototype and qualification plan must cover:

- API replica crash/restart while requests are in flight;
- PostgreSQL primary restart, managed failover, connection reset, and prolonged unavailability;
- network partition between API and database, including ambiguous commit outcomes;
- pool exhaustion, connection leaks, slow queries, lock contention, and transaction serialization/retry behavior;
- stale read replicas and replica lag, proving authorization and read-after-write paths use the required consistency boundary;
- tenant-context leakage across pooled connections and RLS bypass attempts;
- duplicate/retried ingestion and conflicting event-ID reuse;
- schema migration failure and rollback;
- backup/PITR restore, tenant isolation, and tombstone/deletion replay protection;
- database credential rotation and least-privilege service identities.

All denial paths must fail closed for protected data access. Database outage must not change a PrefetchGuard decision already made in the SDK or block the primary application path through an optional telemetry dependency.

## Prototype and acceptance evidence

Before accepting this ADR or claiming HA:

1. Implement a PostgreSQL-backed `TenantEventStore` adapter behind the existing storage contract without changing local SQLite defaults.
2. Run the same collector API and cross-language integration conformance suite against both SQLite and PostgreSQL.
3. Prove tenant isolation with RLS and application-level scope tests, including connection-pool reuse across tenants.
4. Prove idempotency under concurrent multi-process ingestion and ambiguous retry simulation.
5. Exercise primary failover, database outage, pool exhaustion, slow queries, and API replica restart with bounded recovery and explicit error behavior.
6. Measure throughput, p50/p95/p99 latency, CPU, memory, pool occupancy, connection count, and acknowledged-write durability on a documented multi-node environment.
7. Verify backup/PITR restore, migration, rollback, and tenant deletion/tombstone semantics.
8. Publish raw sanitized evidence, exact versions/digests/configuration, workload, uncertainty, deviations, and negative/inconclusive results.

No availability percentage, RPO/RTO, SLA, multi-region support, compliance certification, or production-readiness claim follows from the design or a local CI prototype alone.

## Prototype implementation status — 2026-12-01

The first repository-owned prototype is implemented in `services/collector/src/prefetchguard_collector/postgres_storage.py` as an opt-in `PostgresEventStore` behind the existing `TenantEventStore` contract. It provides a bounded psycopg pool and waiter limit, transaction-local tenant context, forced row-level security, tenant/event uniqueness, deterministic idempotency/conflict behavior, indexed queries, bounded statement/pool waits, and readiness checks. Schema migration uses a non-superuser/non-`BYPASSRLS` migration role; the serving role must be a separate non-owner, non-superuser role. Local SQLite remains the default.

The new `.github/workflows/collector-postgres-conformance.yml` runs the PostgreSQL 16 conformance suite using distinct migration and runtime roles. The tests cover RLS across pooled-connection reuse, no-context denial, cross-tenant API isolation, idempotency/conflicting event reuse, and bounded pool configuration. This is a single PostgreSQL service in CI, not a primary/standby or multi-node failover environment.

## Prototype implementation status — updated 2026-12-02

The initial PostgreSQL event-store adapter and shared PostgreSQL grant/revocation registry are now merged (#261 and #263). PR #268, tracked by #267, adds explicit opt-in ASGI selection for PostgreSQL event storage and a dedicated migration-role command. SQLite remains the default; PostgreSQL startup requires an explicit backend and runtime DSN, and the ASGI runtime does not initialize schema. Event-store and grant-registry pool/statement settings remain bounded by their respective storage contracts.

The PostgreSQL conformance workflow still exercises a single PostgreSQL service with distinct migration and runtime roles. The merged deployment wiring proves backend selection and lifecycle integration; it is not primary/standby failover or multi-replica recovery evidence.

**Unresolved before this ADR can be accepted as a production HA deployment:** automated fencing and old-primary rewind/rejoin, broad client-to-database/WAN partition, managed failover, PITR/restore, migration rollback, external IdP/key rotation, and representative multi-host capacity/soak remain unqualified. Repository-owned synthetic qualification is complete under #241/#262 (PRs #279, #282, #285); deployment-owned validation is separated into #272, #276, and #283. The prototype must not be used to claim production HA, an SLA, RPO/RTO, or production readiness.

## Executable HA qualification implementation — merged 2026-12-02

[PR #279](https://github.com/mojtaba-arvin/prefetchguard/pull/279) merged as `f4f61f5d43890415e565fc2c525429f85e2a1a5c` from exact PR head `e2f206343845cc8f81109ef54aeac4b148d07ddb`. The [Collector PostgreSQL Conformance workflow](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/46955976736) completed successfully, including three fresh, sequential HA-drill attempts on independent disposable PostgreSQL volumes. The exact-head CI and required checks also passed. Each raw attempt report is retained as a workflow artifact and reports `passed` for all 13 exercised cases in the original PR #279 run; the subsequent PR #282/#285 conformance run expands this to 18 cases per attempt. The limitations below remain explicitly unqualified and prevent a production HA claim.

The merged drill covers:
- PostgreSQL 16 primary/streaming-standby startup, WAL catch-up, standby network isolation/reconnect, old-primary network isolation and manual SIGKILL fencing before promotion, abrupt primary loss, promotion, and acknowledged-event recovery;
- two independent storage clients, tenant-scoped result-set verification, four concurrent duplicate writes converging to one logical event, connection termination and pool recovery, bounded pool exhaustion, lock-contention statement timeout, a local TCP proxy that drops PostgreSQL's post-commit `ReadyForQuery` acknowledgement, idempotent retry after the client observes a connection error, and conflicting event-ID rejection;
- two independent ASGI processes using the promoted PostgreSQL event store and shared PostgreSQL grant/revocation registry, synthetic RS256 OIDC/JWKS credentials, cross-replica read-after-write, cross-replica token revocation, graceful peer drain, restart, and persisted-state recovery;
- three fresh attempts with per-attempt raw JSON reports, topology logs, exact source commit, and resolved PostgreSQL image digest.

The reports capture normal storage-operation and fault-injection latency summaries separately, plus API p50/p95/p99 latency summaries, replication catch-up and failover-recovery durations, PostgreSQL connection counts, event-store pool occupancy/queue counters, PostgreSQL container CPU/memory/PID samples, ASGI process RSS/CPU ticks, and harness CPU/RSS. These are small synthetic GitHub-hosted CI samples, not representative capacity or soak evidence.

**Remaining qualification gaps:** the primary and standby plus both ASGI processes share one CI VM; replication is asynchronous; fencing is a manual test action rather than an automated controller; the old primary is not rewound/rejoined after promotion and fencing is manual rather than controller-driven; the partition is Docker-network isolation rather than a broad client-to-database/WAN partition; the commit-ack proxy drops the local PostgreSQL `ReadyForQuery` after commit but does not model a WAN or multi-hop partition; the local self-signed JWKS endpoint does not qualify an external identity provider or key rotation; and managed failover, PITR/restore, multi-host resource limits, deployment-owned filesystem/capacity, and sustained soak remain unqualified.

The merged prototype therefore demonstrates a reproducible repository-owned failure-test increment, not a production HA deployment. It does not establish zero data loss, HA, RPO/RTO, SLA, or production readiness. ADR-010 remains **Proposed** pending the remaining #241/#262 qualification and deployment-owner evidence.

#189 remains the parent production-profile workstream. #241 owns this architecture and prototype; #262 owns the remaining failover and multi-replica qualification; #272 and #276 remain deployment-owner filesystem and capacity/soak gates. The external pilot remains independently gated and is not authorized by this ADR.

## Consequences

- SQLite remains the lightweight, offline-friendly default and remains independently supported.
- PostgreSQL becomes the first candidate for an opt-in HA profile, subject to implementation and measured qualification.
- The collector's storage interface must remain backend-neutral, but backend-specific transaction and error semantics must be explicit rather than hidden behind an overly generic abstraction.
- The first HA profile is deliberately single-region and single-writer; multi-region active-active is deferred until a separate consistency and latency analysis justifies it.
- #207 continues to own bounded capacity/backpressure and local-profile fault qualification; #211 owns recovery drill evidence; #241 owns the HA architecture/prototype and multi-node qualification.

## Review triggers

Revisit this proposal if PostgreSQL cannot meet the measured operational envelope, if the product requires multi-region active-active writes, if RLS/connection-pool isolation cannot be proven, or if a different deployment model becomes a supported product requirement.


## Concurrent-outage and stale-standby qualification — merged 2026-12-02

- [PR #282](https://github.com/mojtaba-arvin/prefetchguard/pull/282) merged as `205f6dec3073b0e4b092ed37a04fb94bf450f8c3`. It adds four concurrent duplicate writes across two independent storage clients and a bounded primary-outage retry after promotion. Exact-head Branch Naming, PR Commit Message Policy, Collector API Tests, CI, and Collector PostgreSQL Conformance passed. The conformance run retained three fresh reports with 17 passing cases each.
- [PR #285](https://github.com/mojtaba-arvin/prefetchguard/pull/285) merged as `1e31e9924a9aef62bbd304c7d04849466960ad0e`. It explicitly checks that an isolated standby remains in recovery and does not expose a primary-only acknowledged write. The API read-after-write contract remains pinned to the primary. Exact-head Branch Naming, PR Commit Message Policy, Collector API Tests, CI, and Collector PostgreSQL Conformance passed. The conformance workflow [run 46968581242](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/46968581242) uploaded artifact 15653267764 containing three fresh attempts; all 18 cases passed in each attempt.
- The resulting repository-owned test matrix covers connection termination/pool recovery, tenant isolation, actual post-commit acknowledgement loss and idempotent retry, concurrent duplicate writes, bounded pool exhaustion, slow-query/lock timeout, standby partition and stale-read boundary, WAL catch-up, old-primary network isolation and manual fencing, primary outage, promotion, post-promotion idempotency/conflict handling, retry after promotion, two ASGI replicas sharing storage and grants, concurrent writes across replicas, and graceful drain/restart.

The three-attempt evidence is still synthetic on one GitHub-hosted VM with asynchronous streaming replication. It does not establish automated fencing, old-primary rewind/rejoin, broad client-to-database/WAN partition, managed failover, PITR, multi-host resource limits, deployment-owned filesystem/capacity, or sustained soak. These deployment-specific requirements are tracked in #272, #276, and #283. #241/#262 close only their repository-owned architecture/prototype and synthetic qualification scope; ADR-010 remains **Proposed** pending deployment evidence. No HA, zero-data-loss, RPO/RTO, SLA, or production-readiness claim is made.
