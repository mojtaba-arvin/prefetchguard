# Collector tenant-administration control-plane contract

**Status:** Implemented API and bootstrap contract (optional; disabled by default)  
**Issue:** #240  
**Related:** #189, #195, #196, #201, ADR-009

## Implemented boundary

The collector exposes liveness/readiness, tenant-scoped event ingestion/query, and an optional administrative router under `/v1/admin`. The routes are implemented in `services/collector/src/prefetchguard_collector/app.py` and covered by `services/collector/tests/test_admin_api.py`. The environment-configured ASGI entrypoint wires the OIDC/JWKS verifier and SQLite or PostgreSQL grant registry when explicitly enabled. The API contract is published in `services/collector/openapi.yaml`.

The administrative API remains disabled by default. It requires a verified Principal with the distinct global `identity:admin` permission and an injected grant registry. Bootstrap and break-glass recovery remain local, out-of-band operations; there is no unauthenticated HTTP bootstrap or recovery route. The SQLite grant registry is single-node only; selecting PostgreSQL does not qualify HA or production operations.

## Security model

- The administrative API is **disabled by default**. Local-first deployments retain their current route surface and do not need a grant database.
- A deployment explicitly enables administration and injects both a trusted principal verifier and a grant-registry service. Missing configuration, registry outage, or verifier failure denies the operation.
- Every request requires a server-verified Principal with the distinct global identity:admin permission. events:read and events:ingest never imply administration.
- identity:admin is a control-plane privilege, not a tenant role. It is intentionally capable of managing grants across tenants; it must only be mapped from an explicitly configured, separately governed administrator role. Tenant identifiers in request bodies identify the target of an authorized grant mutation; they do not establish the actor's authority.
- The API does not accept caller-supplied actor IDs, permissions, principal IDs, or tenant scope for the authenticated actor.
- Self-grant remains prohibited. Bootstrap is one-time and out-of-band; there is no unauthenticated HTTP bootstrap route.
- Audit stores only stable actor identifiers, hashed target/token identifiers, target tenant, role, action, and timestamp. Never log raw subjects, token IDs, credentials, bootstrap tokens, or request bodies.

## Implemented route contract

All routes are under /v1/admin. When administration is disabled (the default), each route returns a stable 404 not-enabled response before authentication or registry access. The ASGI entrypoint explicitly requires complete OIDC configuration and an identity:admin role mapping before enabling the feature.

| Method and route | Required permission | Request fields | Behavior |
|---|---|---|---|
| POST /v1/admin/grants | identity:admin | issuer, subject, tenantId, role | Grant a role; self-grant rejected; repeated identical grant is idempotent |
| DELETE /v1/admin/grants | identity:admin | issuer, subject, tenantId, role | Revoke a role; repeated revoke is idempotent |
| POST /v1/admin/principals:disable | identity:admin | issuer, subject | Disable a principal across all tenants |
| POST /v1/admin/principals:enable | identity:admin | issuer, subject | Re-enable identity only; previously revoked grants are not restored |
| POST /v1/admin/tokens:revoke | identity:admin | issuer, tokenId | Revoke the token identifier; persist only a keyed/hash representation |
| GET /v1/admin/audit | identity:admin | bounded limit and opaque cursor | Read minimized administrative audit metadata; never return raw subject or token identifiers |

The implemented API returns stable error codes for unauthenticated, forbidden, registry unavailable, invalid request, self-grant, and invalid pagination. Authentication failures return 401; authenticated principals without identity:admin return 403. Disabled administration returns 404 before authentication or registry access. Registry failures fail closed and never return success.

## Bootstrap and recovery

1. The deployment operator runs a trusted local administration command against the grant-registry database. It creates a one-time bootstrap secret through issue_bootstrap_token; the secret is written once to a protected owner-only file and is never printed, logged, or stored in the database in plaintext.
2. The operator invokes the local bootstrap CLI, which reads the secret from the protected token file (not a command-line argument, shell history, URL, or environment dump). The operation binds the first administrator's verified issuer/subject to the control-plane administrator role.
3. The bootstrap secret is consumed transactionally and cannot be replayed. Bootstrap is unavailable after the first grant has been created.
4. The first administrator authenticates through the configured identity provider. The provider maps only the explicitly configured administrator role to identity:admin.
5. Recovery from a lost administrator is an offline, operator-controlled process with an auditable break-glass procedure. It must not be implemented as a public unauthenticated reset endpoint.

The initial implementation may use the existing SQLite grant registry for a single-node profile. A production multi-node deployment must not share a SQLite registry file across replicas; it must use the separately qualified HA control-plane storage architecture from #241.

## Transaction and audit requirements

- Each grant/revoke/disable/enable/token-revoke mutation and its audit row commit in one transaction.
- No audit entry is written for a rejected or no-op mutation unless the contract explicitly defines an attempted-operation security event; do not report a mutation as successful before commit.
- Duplicate requests return a stable idempotent result and do not create duplicate audit rows.
- Registry schema migration and backup/restore preserve grant, revocation, bootstrap-consumed, and audit state.
- Audit pagination is bounded and deterministic; access is restricted to administrators and every read is observable without recursively logging sensitive audit content.
- The service must not expose raw issuer subjects or token IDs through error messages, metrics, traces, or structured logs.

## Security and failure-test coverage

- Feature disabled: every /v1/admin route is absent or returns a stable not-enabled response without opening the registry.
- Missing/invalid credential: 401 and zero registry calls.
- Authenticated non-admin (events:read, events:ingest, or both): 403 and zero registry mutations.
- Spoofed actor/tenant/permission fields: ignored or rejected; they never elevate the verified principal.
- Self-grant, unknown issuer/role, invalid tenant, and malformed token identifier: stable denial and no mutation.
- Registry unavailable/locked/read-only: fail closed; no false success response.
- Repeated grant/revoke/disable/enable/token-revoke requests: deterministic idempotent results and one audit event per actual state transition.
- Bootstrap token wrong, consumed, expired by deployment policy, or replayed: denied; no second administrator is created.
- Cross-tenant role administration is possible only for the explicit global identity:admin actor; ordinary tenant principals cannot administer grants even within their own tenant unless a separate, reviewed permission model is added.
- Audit responses and logs never contain raw subjects, raw token IDs, credentials, or bootstrap secrets.

## Compatibility and rollout

- Existing local event endpoints and fixed local profile remain unchanged.
- The administrative router is opt-in and separate from event ingestion/query permissions.
- Deployments must configure an identity provider, administrator-role mapping, grant database, backup/restore, and break-glass owner before enabling the router.
- The local SQLite grant registry is single-process/single-node only. Multi-replica administration waits for #241's backend and failure qualification.
- Do not claim production readiness, compliance, or an SLA from route-level tests alone.


## Out-of-band bootstrap CLI

The collector package provides a local-only bootstrap module. It does not expose a public bootstrap HTTP endpoint.

Create a one-time token file on the host that owns the grant-registry database:

~~~sh
umask 077
python -m prefetchguard_collector.admin \
  --database /var/lib/prefetchguard/grants.sqlite3 \
  issue-bootstrap-token \
  --token-file /run/prefetchguard/bootstrap.token
~~~

The CLI creates the token file exclusively with owner-only permissions (0600 on POSIX), never prints the secret, and refuses to overwrite an existing path. Protect the file and its parent directory as credentials. Do not copy it into logs, CI artifacts, shell arguments, or shared storage.

Consume the token through a local interactive command:

~~~sh
python -m prefetchguard_collector.admin \
  --database /var/lib/prefetchguard/grants.sqlite3 \
  bootstrap-admin \
  --token-file /run/prefetchguard/bootstrap.token
~~~

The CLI prompts for the verified OIDC issuer, administrator subject, control-plane tenant ID, and administrator role. The token is read from the protected file rather than a command-line argument. The registry commits the first administrator and consumes the one-time token transactionally; only after success does the CLI remove the token file. A failed bootstrap leaves the token file available for a controlled retry. The CLI prints only a generic success/failure message, not the token or raw subject.

The database path defaults to PREFETCHGUARD_GRANTS_DB or prefetchguard-grants.sqlite3 and can be overridden with --database. The CLI operates on the single-node SQLite grant registry; it is not a multi-replica administration mechanism. Back up the grant registry using the documented protected backup procedure before changes, and define an operator-owned break-glass recovery process before enabling the HTTP admin router.


## Optional PostgreSQL grant-registry backend

The local-first default remains `SQLiteGrantRegistry`. An opt-in multi-process deployment may select `PostgresGrantRegistry` with:

- `PREFETCHGUARD_GRANTS_BACKEND=postgres`
- `PREFETCHGUARD_GRANTS_POSTGRES_DSN` (runtime DSN for a dedicated non-owner, non-superuser, non-`BYPASSRLS` role)
- Optional bounds: `PREFETCHGUARD_GRANTS_POSTGRES_POOL_SIZE` (1–32, default 4), `PREFETCHGUARD_GRANTS_POSTGRES_POOL_TIMEOUT_SECONDS` (default 1), and `PREFETCHGUARD_GRANTS_POSTGRES_STATEMENT_TIMEOUT_MS` (default 3000)

Before starting the collector, provision the database, schema privileges, and a distinct migration role. Run the schema initializer once with the migration identity:

```bash
PREFETCHGUARD_GRANTS_POSTGRES_MIGRATION_DSN='postgresql://<migration-role>@<host>/<database>' \
  python -m prefetchguard_collector.migrate_grants
```

The migration role must not be a superuser or have `BYPASSRLS`; it creates and owns the schema tables. Configure default table privileges for the runtime role (SELECT/INSERT/UPDATE/DELETE) and sequence privileges (USAGE/SELECT) before migration. The runtime DSN must use a separate role that does not own any registry table and cannot bypass RLS. The ASGI entrypoint always opens the PostgreSQL registry with schema initialization disabled and fails startup if the schema, policy, version, or role checks fail.

Keep migration credentials out of the serving process. Schema version 1 initialization is idempotent; schema changes require a reviewed forward migration. Take a verified backup before migrations and use the database provider's tested restore/PITR procedure for rollback. No automatic destructive downgrade is provided. PostgreSQL grant storage is opt-in; omitting the backend setting preserves the existing SQLite profile.

This backend-selection and single-database CI conformance do not qualify primary failover, multi-replica recovery, PITR, RPO/RTO, SLA, or production readiness. Those remain tracked separately by #262 and the parent architecture qualification in #241.
