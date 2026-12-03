# PrefetchGuard Collector API

Optional HTTP ingestion/query service. The embedded Python/TypeScript SDKs do not depend on this service.

## Local offline deployment

```sh
python -m pip install -e "services/collector[test]"
export PREFETCHGUARD_API_TOKEN="replace-with-a-local-secret"
export PREFETCHGUARD_DB="./prefetchguard-events.sqlite3"
uvicorn prefetchguard_collector.asgi:app --host 127.0.0.1 --port 8000
```

The service binds to localhost in this example. The ASGI entrypoint fails closed when the bearer token is unset or invalid. Its shared environment token maps to the fixed `local` tenant and is intended only for a single-trust-domain local deployment. Do not treat this token as production identity, multi-tenant authentication, or RBAC. Do not expose it publicly without a deployment-specific authentication provider, TLS termination, and network policy.

## Container image

The versioned Collector OCI image is published with each approved stable release, with source-revision metadata and BuildKit SBOM/provenance attestations. See [Collector OCI image usage](./IMAGE.md) for version/digest pinning, Compose pull/no-build commands, upgrade, and rollback. The default Compose workflow continues to build locally unless an image is explicitly selected.

## API

The versioned contract is `openapi.yaml`.

- `GET /healthz`: liveness probe; no secrets or storage details.
- `GET /readyz`: readiness probe.
- `POST /v1/events:batch`: authenticated batch ingestion, up to 100 events and 1 MiB by default.
- `GET /v1/events`: authenticated, paginated query by policy ID and decision result.

Each event has a caller-supplied opaque `eventId` and a decision record validated against the embedded canonical 1.0.0 schema. Extra fields are rejected, so raw prompts, documents, embeddings, tool arguments, headers and customer payloads cannot enter through this API. Tenant identity is not accepted in the event envelope.

Writes are idempotent by tenant ID plus eventId. Invalid records are reported individually with HTTP 207; accepted records remain committed and can safely be retried. Duplicate IDs within a tenant are reported separately and are not inserted again. Requests exceeding the body or batch limits are rejected before ingestion. Query limits are bounded.

## Authentication provider contract

`create_app(..., auth_hook=...)` accepts a trusted `Principal` (or `None` for unauthenticated requests). For backwards compatibility, boolean 1.x hooks remain supported but map only to the fixed `local` tenant; they cannot authorize multi-tenant access. A Principal contains:
- `principal_id`: stable identifier from the verified identity provider;
- `tenant_id`: one tenant/workspace security scope resolved by the server from that identity's grants;
- `permissions`: a set of explicit operation permissions (`events:ingest`, `events:read`).

The hook may be synchronous or asynchronous. A deployment adapter must validate credentials, issuer/audience/expiry and revocation as appropriate, map verified roles to the supported permissions, and resolve the authorized tenant scope. Never construct the principal by copying a tenant ID directly from an untrusted request header, query parameter, or event field. Missing authentication returns 401; missing operation permission returns 403; missing/failed authentication configuration returns 503. The collector does not prescribe a token format or identity provider.

This principal/tenant-scoped storage contract is an initial implementation increment for the proposed opt-in production profile in ADR-009. It does not by itself provide a production-ready identity provider, role administration, high availability, archival, backup/restore, retention/deletion lifecycle, or an SLA.

## Tenant-scoped metadata archive/export

The SQLite backend provides trusted maintenance methods for deterministic tenant archives:

- `export_tenant_archive(actor, tenant_id, path)` requires an actor Principal with `events:export` for that same tenant and writes a versioned JSONL archive containing one tenant's schema-valid event IDs and decision records. The manifest includes the tenant ID, record count, and SHA-256 digest of canonical record lines. Records are ordered by exact UTC event instant and event ID. The destination is published atomically and is never overwritten.
- `verify_tenant_archive(path)` validates the manifest, canonical encoding, decision-record schema, record order, uniqueness, count, and digest.
- `import_tenant_archive(actor, path, target_tenant_id)` requires an actor Principal with `events:import` for that same tenant and imports only into the tenant named by the archive, verifies the content while a transaction is open, rolls back on any error, treats identical existing records as idempotent duplicates, and rejects conflicting event IDs.

Example:

```python
from pathlib import Path

from prefetchguard_collector import SQLiteEventStore

Path("./archives").mkdir(mode=0o700, parents=True, exist_ok=True)
store = SQLiteEventStore("./events.sqlite3")
# Obtain these from the authenticated control-plane; never build them from request claims.
exporter = authenticated_exporter_principal
importer = authenticated_importer_principal
try:
    store.export_tenant_archive(exporter, "workspace-1", "./archives/workspace-1.jsonl")
    manifest = SQLiteEventStore.verify_tenant_archive("./archives/workspace-1.jsonl")
    result = store.import_tenant_archive(importer, "./archives/workspace-1.jsonl", "workspace-1")
finally:
    store.close()
```

These are trusted storage maintenance methods, **not HTTP endpoints**. The actor must hold the matching dedicated permission and the same tenant scope; an ordinary `events:read` principal is insufficient. No remote export/import route is exposed by this release. Protect archive files as tenant data (restricted filesystem permissions, encryption-at-rest where required, access logging, and an explicit retention policy). The SHA-256 digest detects accidental corruption but is not a signature or authenticity proof; use a trusted/signed transport when archives cross trust boundaries. An archive can be imported only into its original tenant; remapping across tenants is prohibited.

Retention deletion writes tenant-scoped tombstones in the same transaction as live-row deletion. Authorized tombstone sidecar export/import carries those markers across copies; sidecar import removes matching live rows atomically, old event-archive replay skips tombstoned IDs, and SQLite backups preserve tombstones. Keep tombstones until every older restorable copy has expired. An already-created archive or immutable backup is not rewritten in place, and immutable media cannot be retroactively erased. This provides logical replay/deletion propagation when the tombstones are retained and applied; it is not proof of physical erasure or cross-copy retention compliance. Operators remain responsible for backup/archive expiry, encryption, key ownership, and immutable-media lifecycle.

## Optional OIDC identity adapter

The production profile can use the optional OIDC/JWKS adapter. Install it separately; the local-first collector and embedded SDKs do not require PyJWT or a remote identity provider:

```sh
python -m pip install -e "services/collector[oidc]"
```

Construct `OidcPrincipalProvider` with an HTTPS issuer, audience, JWKS URL, an explicit asymmetric signing-algorithm allowlist (HMAC and `none` are rejected), a server-side grant resolver, and an allowlisted role-to-permission mapping. Pass the provider as `create_app(..., auth_hook=provider)`. The provider verifies signature, issuer, audience, expiry, issued-at, and required subject/token ID claims using PyJWT; unknown keys can trigger JWKS refresh. JWKS fetch and grant lookup are bounded by configured timeouts.

The grant resolver receives the verified issuer, subject, and token ID on every request. It is responsible for checking principal disablement, token/session revocation, and current tenant/workspace grants against a trusted server-side source. It must return `TenantGrant` objects; request claims and headers never create grants. If the principal has multiple authorized tenants, the optional `X-PrefetchGuard-Tenant` header only selects among grants already returned by the resolver. Unknown roles, missing grants, invalid credentials, and ungranted tenant selections fail closed; identity/JWKS/grant-service outages fail the collector operation rather than falling back to the local principal.

Example configuration (the resolver implementation is deployment-owned and must use its own trusted grant/revocation store):

```python
from prefetchguard_collector import OidcPrincipalProvider, SQLiteEventStore, create_app

provider = OidcPrincipalProvider(
    issuer="https://identity.example.com/",
    audience="prefetchguard-collector",
    jwks_url="https://identity.example.com/.well-known/jwks.json",
    grant_resolver=trusted_grant_resolver,
    role_permissions={
        "collector-reader": {"events:read"},
        "collector-writer": {"events:ingest", "events:read"},
    },
    jwks_timeout_seconds=5,
    grant_timeout_seconds=2,
)
app = create_app(SQLiteEventStore("./events.sqlite3"), auth_hook=provider)
```

Do not map unverified JWT role claims directly to permissions. The resolver must check revocation and grants on each request; this adapter intentionally does not cache positive authorization. Configure the resolver with bounded network/database operations and treat timeout as unavailable. The adapter does not provide a built-in grant database, role administration UI, token issuance, or identity-provider service. Test key rotation, revocation bounds, provider outages, and tenant-grant changes against the actual deployment before production use.

## Server-side tenant grants and revocation registry

`SQLiteGrantRegistry` provides a separate SQLite-backed source for tenant role grants, principal disablement, and token-ID revocation. Pass its `resolve_grants` method to `OidcPrincipalProvider`; the resolver checks principal status, token revocation, and current tenant roles on every request. It stores hashes of issuer/subject and issuer/token identifiers rather than raw subjects or token IDs. Administrative mutations and their audit records are committed transactionally.

Administrative methods (`grant_role`, `revoke_role`, `disable_principal`, `enable_principal`, and `revoke_token`) require a trusted `Principal` with the distinct `identity:admin` permission. Self-grant is rejected. Obtain the actor Principal from a separately authenticated control-plane boundary; never construct it from caller-supplied role or permission claims. This class is an internal service, not an HTTP router, and no unauthenticated administrative endpoint is provided.

Example wiring:

```python
from prefetchguard_collector import (
    OidcPrincipalProvider,
    SQLiteEventStore,
    SQLiteGrantRegistry,
    create_app,
)

registry = SQLiteGrantRegistry("./prefetchguard-grants.sqlite3")
provider = OidcPrincipalProvider(
    issuer="https://identity.example.com/",
    audience="prefetchguard-collector",
    jwks_url="https://identity.example.com/.well-known/jwks.json",
    grant_resolver=registry.resolve_grants,
    role_permissions={
        "collector-reader": {"events:read"},
        "collector-writer": {"events:ingest", "events:read"},
        "collector-admin": {"events:read", "events:ingest", "identity:admin"},
    },
)
app = create_app(SQLiteEventStore("./events.sqlite3"), auth_hook=provider)
```



The registry uses schema version 1 and upgrades the earlier unversioned registry schema additively on open. Unknown future schema versions fail closed. For first-admin bootstrap, run a trusted local provisioning process with filesystem access to the grant database:

```python
registry = SQLiteGrantRegistry("./prefetchguard-grants.sqlite3")
bootstrap_token = registry.issue_bootstrap_token()
# Deliver this one-time token through a secure out-of-band channel; never log it.
registry.bootstrap_admin(
    bootstrap_token,
    "https://identity.example.com/",
    "first-admin-subject",
    "control-plane",
    "collector-admin",
)
```

Configure the OIDC role map so `collector-admin` maps to `identity:admin`. The bootstrap token hash is stored, the token is consumed transactionally, and the bootstrap path cannot be replayed after the first administrator is seeded. The first-admin role assignment is not a network endpoint; protect the local provisioning process and the token delivery channel.

The registry also supports `backup_to(path)` and `SQLiteGrantRegistry.restore_from(backup_path, destination_path)`. These operations use SQLite's online backup API, verify integrity and schema version, and refuse to overwrite existing files. Back up the grant database separately from event data; it contains authorization state and minimized audit records. Test restoration and control-plane access recovery before production use.

The registry does not expose a network administration API, provide a role-management UI, or select an identity provider. A deployment must protect the grant database and control-plane process, provision the initial administrator through a separately trusted bootstrap procedure, and restrict access to audit records. The registry does not store raw credentials, token IDs, prompts, documents, embeddings, MCP arguments/results, or customer payloads. Back up the grant database separately from event data and test its recovery. No production readiness or compliance claim is implied.

## Tenant deletion tombstones and archive recovery

Retention deletion records a tenant-scoped tombstone for every deleted event in the same SQLite transaction. Tombstones contain only the opaque event ID and deletion instant; they do not contain the decision payload. Tombstoned event IDs cannot be reinserted while the marker is retained, and importing an older event archive skips those IDs.

For recovery across an older backup or an archive created before deletion, export the tombstone sidecar from a current source and import it into the restored tenant database **before** importing older event archives:

- `export_tenant_tombstones(actor, tenant_id, path)` requires a same-tenant `events:export` Principal and writes a canonical JSONL sidecar with a count and SHA-256 digest.
- `verify_tenant_tombstones(path)` validates the manifest, canonical encoding, ordering, uniqueness, count, and digest.
- `import_tenant_tombstones(actor, path, target_tenant_id)` requires a same-tenant `events:import` Principal, validates while a transaction is open, records the markers, and deletes any matching live rows in that tenant atomically.

The sidecar is a separate trusted maintenance artifact, not an HTTP endpoint. Retain tombstones for at least as long as any backup or archive that could be restored; do not purge markers while an older copy remains eligible for restoration. An immutable backup/archive cannot be retroactively rewritten. Restore operators must replay the latest tombstone sidecar before restoring event archives. SHA-256 detects accidental corruption but is not an authenticity signature; protect the sidecar and use a trusted signed transport if it crosses trust boundaries. This does not claim physical erasure from immutable media.

## Storage and compatibility

SQLite is the lightweight local backend, with WAL mode, a busy timeout, tenant-scoped event IDs, and indexed tenant/policy/result queries. The new `TenantEventStore` interface requires tenant scope on every write and query. The legacy `EventStore` interface remains supported through a local-only adapter; it rejects non-local tenant access. Existing pre-tenant SQLite databases are migrated by assigning existing rows to the fixed `local` tenant; this preserves local data without trusting request metadata. Back up the database before upgrades and verify the migration in a staging copy.

Storage failures are returned as service-unavailable errors; callers can retry idempotently. Collector availability remains optional and does not change SDK governance decisions.

## Load synthetic demo events

The repository includes schema-valid decision fixtures under `schemas/decision/fixtures/valid/`. To ingest one, send a JSON envelope:

```sh
FIXTURE=$(cat ../../schemas/decision/fixtures/valid/allow.json)
curl --fail-with-body \
  -H "Authorization: Bearer $PREFETCHGUARD_API_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"schemaVersion\":\"1.0.0\",\"events\":[{\"eventId\":\"demo-allow-001\",\"decisionRecord\":$FIXTURE}]}" \
  http://127.0.0.1:8000/v1/events:batch
```

Query the local store:

```sh
curl -H "Authorization: Bearer $PREFETCHGUARD_API_TOKEN" \
  "http://127.0.0.1:8000/v1/events?decision_result=allow&limit=50"
```

## Tenant-scoped retention and SQLite recovery primitives

A deployment may supply a per-tenant `TenantRetentionPolicy(retention_seconds=...)` to the trusted `SQLiteEventStore.apply_retention_policy(tenant_id, policy, now=...)` maintenance method. The cutoff is computed from an explicit timezone-aware clock (UTC-normalized) and deletes only events strictly older than that cutoff. A disabled policy is a no-op. The policy object is configuration input; it is not persisted, scheduled, or remotely mutable by the collector. The deployment control plane owns policy storage, schedule, actor authorization, audit, and operational retry behavior.

The SQLite backend stores an exact UTC-microsecond sort key derived from each RFC 3339 `occurredAt` value. Existing local and tenant-scoped databases are migrated on open; migrations reject timestamps without an explicit timezone rather than silently applying the host's local timezone. Queries sort by the represented instant, not by the original offset-bearing string.

The storage backend exposes trusted maintenance methods:

- `delete_before(tenant_id, occurred_before)` deletes only rows in the named tenant whose event instant is strictly earlier than the supplied timezone-aware RFC 3339 cutoff. The cutoff must include `Z` or an explicit UTC offset. It returns the deleted row count.
- `backup_to(path)` uses SQLite's online backup API to produce a consistent snapshot, checks source and snapshot integrity, and atomically publishes the file without overwriting an existing path.
- `SQLiteEventStore.restore_from(backup_path, destination_path)` verifies the backup and restores it to a new path; it refuses to overwrite an existing destination.

Example trusted maintenance code:

```python
from prefetchguard_collector import SQLiteEventStore

store = SQLiteEventStore("./prefetchguard-events.sqlite3")
try:
    deleted = store.delete_before("workspace-1", "2026-01-01T00:00:00Z")
    store.backup_to("./backups/events-2026-01-01.sqlite3")
finally:
    store.close()

restored = SQLiteEventStore.restore_from(
    "./backups/events-2026-01-01.sqlite3",
    "./recovery/events-restored.sqlite3",
)
restored.close()
```

These methods are storage-layer maintenance primitives, **not public HTTP endpoints**. Do not expose deletion or backup/restore remotely until a dedicated permission, operator audit trail, and complete authorization path are implemented. Backup files contain tenant metadata and must be protected as sensitive operational data with restricted filesystem access, encryption-at-rest where required, and a documented deletion schedule. A successful SQLite integrity check is not by itself a disaster-recovery exercise; operators must periodically restore into an isolated path and verify tenant counts, sample records, and application behavior. No RPO/RTO or retention SLA is claimed by this implementation.

## Boundaries

The default ASGI entrypoint remains a local-first single-token deployment. The new principal and tenant-scoped storage interfaces are foundations for an opt-in production profile, not proof of complete multi-tenant isolation across every deployment path. Role administration, token lifecycle integration, export/administrative authorization, HA, archival, backup/restore, retention/deletion guarantees, load/failure qualification, and operational SLOs remain separate acceptance work under #189.



## Storage integration migration

The collector keeps its existing 1.x package version and HTTP event-envelope version. Legacy boolean auth hooks and custom `EventStore` backends continue to work in the fixed `local` tenant only. They are never treated as multi-tenant merely because a request contains a tenant identifier.

To enable tenant-scoped access, return a `Principal` resolved from verified identity and server-side grants, and implement the `TenantEventStore` protocol with mandatory tenant scoping in every read and write. See [the tenant-scope migration guide](../../docs/migrations/collector-tenant-scope.md). The built-in SQLite store performs the local-tenant migration automatically.


## Archive encryption, authenticity, and key ownership

The collector currently writes JSONL event archives and tombstone sidecars as ordinary filesystem files. SHA-256 manifests detect accidental corruption but do **not** authenticate the exporter or prevent a malicious party from replacing both records and digest. The collector does not encrypt archives or manage signing keys. Treat archive and tombstone directories as sensitive tenant metadata: restrict filesystem permissions, use deployment-managed encrypted volumes/backups, and protect copies in transit.

The deployment owner is responsible for encryption and signing key ownership, generation, storage, access policy, rotation, revocation, and recovery. Keep keys outside the collector database, environment files, archive manifests, and artifacts. If archives cross a trust boundary, wrap them in a deployment-controlled authenticated envelope or trusted signed transport and retain the verification-key history needed for the full archive-retention period. Do not treat the current SHA-256-only format as an authenticity guarantee. Immutable backup/archive media cannot be retroactively erased; use the tombstone sidecar to prevent deleted records from re-entering restored live storage, and expire old copies according to the deployment's approved retention policy.


### Bounded request admission

`create_app(max_concurrent_requests=16)` admits at most 16 active requests per process by default. The environment-configured ASGI entrypoint exposes the same setting as `PREFETCHGUARD_MAX_CONCURRENT_REQUESTS` (default `16`, accepted range `1..256`); invalid, zero, negative, or over-limit values fail startup. Excess requests are rejected immediately with HTTP 503 (`detail.code=overloaded`) and `Retry-After: 1` before the body is read; the collector does not queue them. `/healthz` and `/readyz` bypass the admission counter. This remains a per-process limit: with multiple workers the process limits multiply, and the deployment-wide database budget must account for every worker/replica and both database pools. It is not a distributed semaphore or a global connection/memory limit. Keep the 1 MiB request-body limit and 100-event batch limit in place.


## Opt-in OIDC deployment and tenant administration

The ASGI entrypoint remains local-first unless explicitly configured. The remote administrative API is **disabled by default**. Do not set `PREFETCHGUARD_ADMIN_ENABLED=true` until the deployment has an operator-owned identity provider, protected grant-registry storage, TLS/network controls, backups, and at least two independently controlled administrator identities.

Install the optional identity dependency:

```sh
python -m pip install -e "services/collector[oidc]"
```

Configure all four OIDC settings. The role map is deployment-owned JSON and is the only mapping from server-side registry roles to collector permissions; JWT role claims are not trusted as authorization input.

```sh
export PREFETCHGUARD_DB=/var/lib/prefetchguard/events.sqlite3
export PREFETCHGUARD_GRANTS_DB=/var/lib/prefetchguard/grants.sqlite3
export PREFETCHGUARD_OIDC_ISSUER=https://identity.example.com/
export PREFETCHGUARD_OIDC_AUDIENCE=prefetchguard-collector
export PREFETCHGUARD_OIDC_JWKS_URL=https://identity.example.com/.well-known/jwks.json
export PREFETCHGUARD_OIDC_ALGORITHMS=RS256
export PREFETCHGUARD_OIDC_ROLE_PERMISSIONS='{"collector-reader":["events:read"],"collector-writer":["events:read","events:ingest"],"collector-admin":["identity:admin"]}'
export PREFETCHGUARD_ADMIN_ENABLED=true
uvicorn prefetchguard_collector.asgi:app --host 0.0.0.0 --port 8000 --workers 1
```

The role mapping must be reviewed as a privileged deployment artifact. In particular, map `identity:admin` only to a separately governed administrator role; do not combine it with ordinary reader/writer roles. When administration is enabled, startup fails closed if OIDC settings are incomplete, the role map is malformed, or no role explicitly maps to `identity:admin`. The setting accepts only the literal values `true` or `false`. If OIDC settings are absent and administration is disabled, the original fixed-local-tenant bearer-token profile is retained.

The implemented remote administrative routes are documented in [the OpenAPI contract](./openapi.yaml):

| Method | Route | Permission | Purpose |
|---|---|---|---|
| POST | `/v1/admin/grants` | `identity:admin` | Grant a role to an identity |
| DELETE | `/v1/admin/grants` | `identity:admin` | Revoke a role |
| POST | `/v1/admin/principals:disable` | `identity:admin` | Disable an identity across its grants |
| POST | `/v1/admin/principals:enable` | `identity:admin` | Re-enable identity without restoring revoked grants |
| POST | `/v1/admin/tokens:revoke` | `identity:admin` | Revoke an identity-provider token ID |
| GET | `/v1/admin/audit` | `identity:admin` | Read bounded, minimized audit metadata |

Every route returns `404 admin_not_enabled` while the feature is disabled. When enabled, missing credentials return 401, non-admin principals return 403, malformed requests are rejected, and registry failures return 503. Mutation responses contain only `changed: boolean`; raw subjects and token IDs are not returned.

The default registry is local SQLite and is supported as a single-node control plane only. Run one Uvicorn worker for this profile; do not share the database file across hosts or replicas. The ASGI entrypoint also supports the opt-in `PostgresGrantRegistry` through `PREFETCHGUARD_GRANTS_BACKEND=postgres` and `PREFETCHGUARD_GRANTS_POSTGRES_DSN`, with its own pool and migration settings. For multi-replica OIDC deployments, use a PostgreSQL grant registry and PostgreSQL event store with separate runtime/migration roles and a deployment-wide connection budget; do not infer HA or failover readiness from backend availability alone. The OIDC adapter verifies signature, issuer, audience, expiry and required claims; role grants, principal disablement and token revocation are re-read from the server-side registry on every request. Identity/JWKS/registry failures fail closed. Configure TLS, reverse-proxy request limits, network access, database permissions, and deployment secrets outside this package.

### First administrator bootstrap

Run bootstrap on the host that owns the grant database, using an owner-only directory on a local filesystem. The token is not printed or passed as a command-line argument:

```sh
install -d -m 0700 /run/prefetchguard
python -m prefetchguard_collector.admin \
  --database "$PREFETCHGUARD_GRANTS_DB" \
  issue-bootstrap-token \
  --token-file /run/prefetchguard/bootstrap.token
python -m prefetchguard_collector.admin \
  --database "$PREFETCHGUARD_GRANTS_DB" \
  bootstrap-admin \
  --token-file /run/prefetchguard/bootstrap.token
```

The interactive command prompts for the exact OIDC issuer, the administrator's immutable subject, a control-plane tenant identifier, and the role name `collector-admin`. Confirm the subject with the identity-provider administrator through a trusted channel before running it. The CLI consumes the token transactionally and removes its file only after commit. Verify that the identity provider issues a token for that subject and that the server-side grant resolves to the intended administrator permissions before enabling the API.

Provision at least two separately controlled administrator identities before enabling remote administration. Keep emergency identities disabled or tightly governed at the identity provider, monitor their use, and periodically test that the normal role assignment and revocation path works. Do not share administrator credentials or use one service account as the only recovery principal.

### Backup and administrator recovery

The grant registry contains authorization state and minimized audit records and must be backed up separately from event data. Use the registry's online backup API from a trusted local maintenance process; publish to a new, owner-only destination and protect the backup with the deployment's encryption/access controls:

```python
from prefetchguard_collector import SQLiteGrantRegistry

registry = SQLiteGrantRegistry("/var/lib/prefetchguard/grants.sqlite3")
try:
    registry.backup_to("/var/lib/prefetchguard/backups/grants-before-change.sqlite3")
finally:
    registry.close()
```

For routine administrator turnover, use the authenticated admin API to grant the approved role to a second verified identity, verify its access, and only then revoke or disable the departing identity. For a lost identity-provider administrator, recover the identity-provider role assignment through that provider's own audited break-glass process; do not bypass PrefetchGuard authorization or edit JWT claims. For a damaged grant database, stop all collector processes, preserve the damaged file for investigation, restore a verified protected backup to a new path, run integrity checks, and validate both administrator identities and revocation state before switching the deployment back. Never overwrite the only backup or restore a database into a live process.

A complete break-glass path for the case where **all** administrator grants are lost (or no valid backup remains) is not provided by the current CLI. Do not improvise SQL edits or expose an unauthenticated recovery endpoint. Keep remote administration disabled and treat that scenario as a controlled maintenance incident until a separately reviewed offline recovery utility and operator procedure are available. This is a known limitation tracked by #240. The SQLite registry is not an HA control plane; do not infer multi-node availability from these procedures.


### Offline break-glass recovery when every administrator grant is lost

The optional offline recovery command is a last-resort local maintenance path, not a network API. Install its cryptographic extra:

```sh
python -m pip install -e "services/collector[recovery]"
```

The deployment owner must provision an owner-only trust document containing at least two distinct Ed25519 public keys, a two-person approval threshold, and the exact allowlisted administrator role(s). Keep the corresponding private keys outside the collector host and outside the application, database, environment, and normal deployment secrets. Rotate trust by changing the protected public-key document through the deployment's controlled configuration process; remove retired keys before accepting new approvals.

Trusted-key document format:

```json
{
  "version": "1.0.0",
  "requiredApprovals": 2,
  "allowedAdminRoles": ["collector-admin"],
  "keys": [
    {"keyId": "ops-a", "publicKey": "BASE64_ED25519_PUBLIC_KEY_A"},
    {"keyId": "ops-b", "publicKey": "BASE64_ED25519_PUBLIC_KEY_B"}
  ]
}
```

Two independent approvers sign the exact canonical UTF-8 JSON encoding of the `payload` object (keys sorted, compact separators, no extra whitespace) using Ed25519. The signed payload is an explicit one-time approval:

```json
{
  "version": "1.0.0",
  "payload": {
    "nonce": "64-lowercase-hex-characters",
    "issuedAt": "2026-12-01T12:00:00Z",
    "expiresAt": "2026-12-01T12:05:00Z",
    "issuer": "https://identity.example.com/",
    "subject": "verified-immutable-subject",
    "tenantId": "control-plane",
    "role": "collector-admin",
    "incidentId": "INC-2026-001"
  },
  "signatures": [
    {"keyId": "ops-a", "signature": "BASE64_ED25519_SIGNATURE_A"},
    {"keyId": "ops-b", "signature": "BASE64_ED25519_SIGNATURE_B"}
  ]
}
```

The approval expires within five minutes, permits only a role in the trusted allowlist, and requires signatures from distinct trusted keys. Both approval and trust files must be regular, non-symlink, current-user-owned files with mode `0600`. Use a separate owner-only replay-ledger directory on durable local storage; it must not be the grant database directory and must not be rolled back with a grant-registry backup.

First verify the approval without changing the grant registry or replay ledger:

```sh
install -d -m 0700 /var/lib/prefetchguard/recovery-ledger
chmod 0600 /etc/prefetchguard/recovery-trusted-keys.json /run/prefetchguard/recovery-approval.json
python -m prefetchguard_collector.admin \
  --database "$PREFETCHGUARD_GRANTS_DB" \
  recover-admin \
  --approval-file /run/prefetchguard/recovery-approval.json \
  --trusted-keys-file /etc/prefetchguard/recovery-trusted-keys.json \
  --replay-ledger-dir /var/lib/prefetchguard/recovery-ledger
```

After two-person incident authorization and an operator confirmation, repeat with `--apply`. The command refuses recovery while any active grant for an allowlisted administrator role exists, refuses to re-enable a disabled principal, and adds only the exact approved issuer/subject/tenant/role grant. It records a minimized audit entry using a digest of approver key IDs and a hashed target identity. It never writes raw approval signatures, recovery credentials, subject, or token IDs into the grant registry or logs.

The nonce marker is created atomically **before** the grant mutation. If the database mutation fails after nonce consumption, the approval is burned; obtain a new two-person approval rather than retrying the same artifact. If the replay-ledger directory is lost or restored from an old copy, stop recovery operations, rotate the trusted approver key set, and establish a fresh owner-only ledger before accepting new approvals. Back up and protect this ledger independently from the grant database; never restore it from an older snapshot. Host compromise or compromise of both approver keys is outside this mechanism's protection boundary.

The command is local-only and is not exposed by the FastAPI application. Dry-run is the default; mutation requires the explicit `--apply` flag. This procedure does not replace identity-provider recovery, routine two-admin provisioning, or operator review. Do not run it on a live or untrusted host.


## PostgreSQL tenant-store prototype (experimental; not an HA claim)

SQLite remains the default local-first backend. An optional PostgreSQL `TenantEventStore` prototype is available for conformance testing and architecture evaluation:

```sh
python -m pip install -e "services/collector[postgres]"
```

The PostgreSQL adapter uses a bounded psycopg pool (pool size 1–32, at most the same number of waiters, bounded pool wait and statement timeouts), a unique `(tenant_id, event_id)` key, deterministic duplicate/conflict behavior, indexed tenant-scoped queries, and transaction-local tenant context. PostgreSQL row-level security is enabled and forced on the event table; the policy derives visibility from `current_setting('prefetchguard.tenant_id', true)`. The setting is applied with `set_config(..., true)` inside every data transaction and therefore resets when the pooled connection returns to the pool. Missing context denies row access. Readiness checks database connectivity and the event table.

Use separate database roles. The schema/migration role must be non-superuser and must not have `BYPASSRLS`; it owns the schema objects. The runtime role must be a non-superuser, non-owner, non-`BYPASSRLS` role with only the required schema usage and table DML grants. Do not run the runtime service as a table owner or superuser. The adapter verifies the RLS policy, forced-RLS flag, absence of extra policies, schema version, and runtime-role privileges when `initialize_schema=False`.

A controlled migration bootstrap (run as a database administrator, substitute managed secrets, and use TLS/verified CA settings in production):

```sql
CREATE ROLE prefetchguard_migrator LOGIN PASSWORD '<managed-migration-secret>' NOSUPERUSER NOBYPASSRLS;
CREATE ROLE prefetchguard_app LOGIN PASSWORD '<managed-runtime-secret>' NOSUPERUSER NOBYPASSRLS;
GRANT CONNECT ON DATABASE prefetchguard TO prefetchguard_migrator, prefetchguard_app;
GRANT USAGE, CREATE ON SCHEMA public TO prefetchguard_migrator;
GRANT USAGE ON SCHEMA public TO prefetchguard_app;
ALTER DEFAULT PRIVILEGES FOR ROLE prefetchguard_migrator IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO prefetchguard_app;
```

Run the schema initializer once with the migration role, then construct the serving store with the runtime role and `initialize_schema=False`:

```python
import os

from prefetchguard_collector import PostgresEventStore, create_app

# Run only in a controlled migration step with the non-superuser schema owner.
migration_store = PostgresEventStore(
    os.environ["PREFETCHGUARD_POSTGRES_MIGRATION_DSN"],
    initialize_schema=True,
)
migration_store.close()

# Use this non-owner role in the serving process.
store = PostgresEventStore(
    os.environ["PREFETCHGUARD_POSTGRES_DSN"],
    pool_size=4,
    pool_timeout=1.0,
    statement_timeout_ms=5000,
    initialize_schema=False,
)
app = create_app(store, auth_hook=deployment_auth_provider)
```

The database connection budget is multiplicative: `replica_count × pool_size`, plus migration/monitoring/administrative connections. Set the pool size from a deployment-wide budget before increasing replicas. Pool exhaustion and database errors fail the collector operation with a retryable storage-unavailable response; clients must retry with the same tenant-scoped event ID. The first prototype is single-region/single-writer and sends reads to the primary.

**Important limitations:** this is an event-store prototype, not a complete HA deployment profile. PostgreSQL-backed event storage and grant/revocation storage are independently selectable, but both must be configured for a multi-replica OIDC topology; leaving the grant registry on SQLite retains a single-node control-plane boundary. PostgreSQL primary failover, network partitions, ambiguous commit behavior, multi-node restart, PITR, migration rollback, and representative resource measurements remain unqualified. Do not use shared SQLite mounts, claim HA/SLA/RPO/RTO, or switch production traffic based only on the CI conformance workflow. Deployment-owned qualification is tracked under #272, #276, and #283.


## ASGI PostgreSQL event-store deployment

The environment-configured ASGI entrypoint keeps SQLite as its default. To opt in to the PostgreSQL event store, install the PostgreSQL extra and set:

```sh
PREFETCHGUARD_STORAGE_BACKEND=postgres
PREFETCHGUARD_POSTGRES_DSN=postgresql://<runtime-role>@<database-host>/<database>
PREFETCHGUARD_POSTGRES_POOL_SIZE=4
PREFETCHGUARD_POSTGRES_POOL_TIMEOUT_SECONDS=1
PREFETCHGUARD_POSTGRES_STATEMENT_TIMEOUT_MS=5000
```

Run the one-off schema migration separately with the dedicated migration role before starting the service:

```sh
PREFETCHGUARD_POSTGRES_MIGRATION_DSN=postgresql://<migration-role>@<database-host>/<database> \
  python -m prefetchguard_collector.migrate_events
```

The ASGI runtime uses only `PREFETCHGUARD_POSTGRES_DSN` and always opens the store with schema initialization disabled. Never give the serving process the migration role. Keep credentials in the deployment secret manager; the examples above are placeholders and must use TLS/verified CA settings for remote databases.

This selection changes only event storage. SQLite remains the default and existing local deployments are unchanged. Backend selection and a single PostgreSQL conformance service do not establish primary/standby failover, multi-replica recovery, ambiguous-commit behavior, PITR, an SLA, RPO/RTO, or production readiness. See #241 and #262 for the separate architecture and failover qualification; do not enable multiple API replicas until those gates have evidence.
