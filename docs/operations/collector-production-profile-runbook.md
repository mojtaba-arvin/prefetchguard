# Collector production operating profile — deployment runbook

**Status:** implementation and synthetic qualification guide; not a production-readiness certification  
**Parent:** #189  
**Architecture:** ADR-009 (production profile), ADR-010 (optional PostgreSQL HA storage)  
**Deployment-owned evidence:** #272 (SQLite target filesystem), #276 (host capacity/soak), #283 (PostgreSQL HA failover)

This document consolidates the repository-owned deployment contracts into one operator runbook. It does not authorize deployment, external host access, pilot execution, or destructive fault injection. Obtain the deployment owner's written approval for the target, test window, synthetic data, and rollback plan before connecting to deployment-owned infrastructure.

## 1. Supported operating profiles

| Profile | Intended use | Storage / identity | Operating boundary |
|---|---|---|---|
| Local-first | Embedded/local use and single-trust-domain service | SQLite; fixed `local` tenant; local bearer token | One process, one node; SQLite remains default |
| Opt-in PostgreSQL | Separately deployed collector API replicas | PostgreSQL event store and grant registry; OIDC/JWKS plus server-side grants | Synthetic CI exercises two ASGI replicas and primary/standby; production failover, fencing, PITR and host envelope require #283/#276 |
| Pilot template | Bounded, explicitly approved non-production evaluation | Operator-selected, pinned deployment configuration | Requires #130/#131/#193 approval; template alone is not authorization |

The collector is optional. SDK governance decisions and primary application requests must not depend on collector availability. Never use a shared SQLite file or network filesystem as a multi-host database.

## 2. Pre-deployment admission

Record and approve all of the following before a deployment is made:

- deployment owner, service owner, security reviewer, rollback owner, and incident contact;
- target identifier, region/availability zones, OS/runtime, container/image digest, source commit, and software lockfiles;
- storage backend, database version/plan, encryption, backup/PITR, retention, deletion, and restore ownership;
- ingress, TLS termination, private network boundaries, DNS, firewall policy, and outbound identity-provider access;
- identity issuer/audience/JWKS trust, signing algorithms, role mapping, grant bootstrap, revocation and break-glass ownership;
- request/body/batch limits, per-process admission, worker/replica count, database pool sizes/timeouts, CPU/memory/storage limits;
- health/readiness probes, logs/metrics/alerts, maintenance window, test-data deletion, rollback and recovery procedure.

No credentials, token values, private keys, DSNs, customer data, prompts, documents, embeddings, or MCP arguments/results belong in the deployment record or evidence bundle.

## 3. PostgreSQL profile configuration

Install the optional dependency:

```sh
python -m pip install -e "services/collector[postgres,oidc]"
```

The runtime uses two separate database identities and two bounded pools. Configure deployment secrets through the operator's secret manager; the values below are names and example defaults, not credentials:

| Setting | Meaning | Default / constraint |
|---|---|---|
| `PREFETCHGUARD_STORAGE_BACKEND` | Select event storage | `sqlite` by default; set `postgres` explicitly |
| `PREFETCHGUARD_POSTGRES_DSN` | Runtime event-store DSN | Required for PostgreSQL; runtime role only |
| `PREFETCHGUARD_POSTGRES_POOL_SIZE` | Per-process event-store pool | 4; 1–32 |
| `PREFETCHGUARD_POSTGRES_POOL_TIMEOUT_SECONDS` | Bounded pool wait | 1 second |
| `PREFETCHGUARD_POSTGRES_STATEMENT_TIMEOUT_MS` | SQL statement timeout | 5000 ms |
| `PREFETCHGUARD_GRANTS_BACKEND` | Grant registry backend | `sqlite` by default; set `postgres` for replicas |
| `PREFETCHGUARD_GRANTS_POSTGRES_DSN` | Runtime grant-registry DSN | Required for PostgreSQL grants; runtime role only |
| `PREFETCHGUARD_GRANTS_POSTGRES_POOL_SIZE` | Per-process grant pool | 4; 1–32 |
| `PREFETCHGUARD_GRANTS_POSTGRES_POOL_TIMEOUT_SECONDS` | Bounded grant-pool wait | 1 second |
| `PREFETCHGUARD_GRANTS_POSTGRES_STATEMENT_TIMEOUT_MS` | Grant SQL timeout | 3000 ms |
| `PREFETCHGUARD_OIDC_ISSUER` | Exact trusted issuer | Required with OIDC |
| `PREFETCHGUARD_OIDC_AUDIENCE` | Expected token audience | Required with OIDC |
| `PREFETCHGUARD_OIDC_JWKS_URL` | HTTPS JWKS endpoint | Required with OIDC |
| `PREFETCHGUARD_OIDC_ALGORITHMS` | Asymmetric signing allowlist | RS256 by default |
| `PREFETCHGUARD_OIDC_ROLE_PERMISSIONS` | Deployment-owned role map | JSON mapping; never trust JWT role claims |
| `PREFETCHGUARD_ADMIN_ENABLED` | Enable protected admin routes | `false`; only literal true/false accepted |

Run schema initialization as a controlled, one-off migration step with the dedicated non-superuser migration role:

```sh
PREFETCHGUARD_POSTGRES_MIGRATION_DSN="$MIGRATION_DSN" \
  python -m prefetchguard_collector.migrate_events
```

Run the grant-registry schema migration separately with its own migration role before starting replicas:

```sh
PREFETCHGUARD_GRANTS_POSTGRES_MIGRATION_DSN="$GRANTS_MIGRATION_DSN" \
  python -m prefetchguard_collector.migrate_grants
```

The serving process must use the runtime DSNs, separate non-owner/non-superuser/non-`BYPASSRLS` roles, and schema initialization disabled. Never pass either migration DSN to the service. Configure TLS with certificate verification for remote databases. Do not assume a schema migration on the event database also migrates the grant registry.

The deployment-wide database connection budget is:

`replica_count × (event_pool_size + grants_pool_size) + migration/monitoring reserve`.

Keep the replica count and pool values within the database's reserved connection budget. The per-process admission cap is not a global host or database limit.

## 4. Identity, authorization, and tenant boundaries

- Use the OIDC/JWKS adapter only with an operator-controlled HTTPS issuer and asymmetric signing algorithm allowlist.
- The server-side grant registry is authoritative for tenant roles, principal disablement, and token revocation. Resolve grants on every request; fail closed on issuer/JWKS/registry failure.
- Keep `identity:admin` restricted to separately governed administrators. Do not combine it with ordinary reader/writer roles.
- Keep the remote administrative API disabled until an operator-owned IdP, protected grant storage, TLS/network controls, backups, and at least two independently controlled administrator identities exist.
- Never derive a tenant from an untrusted header, query parameter, or event body. Tenant scope must come from the verified principal and current grant.
- Preserve forced PostgreSQL RLS and transaction-local tenant context. The runtime role must not own tables, be superuser, or have `BYPASSRLS`.
- Treat archives and backups as tenant data. SHA-256 integrity checks are not signatures or authenticity proof.

## 5. Health, traffic, and shutdown

- `GET /healthz` is process liveness; `GET /readyz` is readiness and must reflect storage dependency health.
- Keep request body and batch limits enabled (1 MiB and 100 events by default). Keep pagination and bounded admission.
- Configure reverse-proxy rate/connection limits and TLS independently; the in-process admission limit does not bound proxy queues or all workers collectively.
- On overload or storage outage, expect bounded errors and safe retry using the same tenant/event ID. Do not retry with a newly generated event ID after an ambiguous outcome.
- During rollout, drain one replica at a time, wait for readiness transitions and graceful shutdown, and verify the peer continues serving. Confirm storage/grant pools close cleanly.
- Never route authorization or immediate read-after-write decisions to an asynchronous read replica.

## 6. Retention, backup, restore, and deletion

- Configure tenant retention policy and schedule in the trusted deployment control plane; the collector's storage maintenance primitive does not provide a remote policy scheduler.
- Keep backups in an access-controlled, encrypted destination with a documented retention and deletion owner.
- Verify source and backup integrity, tenant counts/isolation, deterministic sample events, restore-to-new-path behavior, and post-restore restart/reopen.
- Account for archive and backup snapshots: deleting a live event does not rewrite old copies. Tombstone/deletion propagation and immutable-media limits must be reflected in the retention policy.
- For PostgreSQL, qualify database-native backup/PITR and grant-registry recovery on the actual service before relying on them.
- Record backup/restore commands, timestamps, exact source commit/configuration, sizes, integrity results, failures, and acknowledged-write boundaries.

## 7. Required monitoring and operational limits

At minimum, capture and alert on:

- accepted/rejected/duplicate events, request error classes, request/body limits, and ingestion/query p50/p95/p99;
- process restarts, health/readiness transitions, graceful-drain duration, and replica count;
- per-process admission occupancy, event/grant pool size, checked-out connections, waiters, pool timeouts, SQL timeouts;
- database connections, replication lag/role, storage utilization and I/O, CPU and cgroup memory;
- OIDC/JWKS/grant resolution failures and denied authorization outcomes, without logging tokens or sensitive claims;
- backup age, backup/restore result, retention/deletion job result, and audit integrity.

Do not turn hosted-runner synthetic benchmark numbers into production limits. Establish thresholds on the deployment-owned host and database with a fixed workload, sustained and repeat runs, and explicit resource quotas.

## 8. Qualification gates and current evidence

| Gate | Current boundary | Owner work |
|---|---|---|
| Tenant/authentication/storage contracts | Repository implementation and negative tests exist; actual IdP and grants still require deployment configuration | Deployment owner |
| PostgreSQL HA topology/fault injection | Synthetic primary/standby and two-ASGI-replica CI; three fresh attempts; no production failover claim | #262; deployment validation #283 |
| SQLite target filesystem | Hosted synthetic backup/recovery only; not the target volume/physical ENOSPC | #272 |
| Sustained capacity/soak | Hosted synthetic benchmarks only; not the actual cgroup/storage/network envelope | #276 |
| Independent pilot | No external access or execution implied | #130/#131/#193 |

Before treating a profile as operationally qualified, retain the exact image digest, commit, configuration (without secrets), workload, run commands, raw artifacts, checksums, failed/inconclusive runs, rollback result, and operator approval. Do not claim SLA, availability percentage, zero data loss, RPO/RTO, compliance certification, or production readiness from repository CI.

## 9. Rollback and incident response

1. Stop or disable telemetry export/prefetch using the operator-approved control; primary application requests must continue without the collector.
2. Drain collector replicas and stop ingestion without deleting the database or backups.
3. Revert to the previously recorded image/configuration and verify readiness and tenant-scoped reads.
4. If storage schema changed, use the separately rehearsed migration rollback/restore procedure; do not assume application rollback reverses a database migration.
5. Verify the backup and restore point before any destructive cleanup.
6. Apply the approved retention/deletion process to synthetic test data and verify the result.
7. Record UTC timeline, operator role, exact actions, observed loss/uncertainty, recovery duration, and deviations.

A rollback that has not been exercised on the target environment is a plan, not evidence of recovery capability.
