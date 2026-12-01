# Tenant-scoped collector integration migration

**Applies to:** existing PrefetchGuard collector 1.x integrations  
**Related:** Issue #189, PR #192  
**HTTP API:** The event envelope remains version 1.0.0. The Python package version remains aligned with the repository's monorepo release metadata.

## Compatibility policy

Tenant isolation cannot safely be added by trusting a tenant ID supplied by a caller or by filtering only at the HTTP layer. The collector therefore introduces a separate tenant-aware storage contract while retaining existing local-only integration behavior.

- Existing boolean authentication hooks remain supported and map to the fixed `local` tenant only.
- Existing custom `EventStore` implementations remain supported through a local-only adapter.
- A legacy store cannot serve a non-local tenant. The adapter returns a forbidden response rather than exposing unscoped data.
- Multi-tenant deployments must return a trusted `Principal` and provide a tenant-aware `TenantEventStore`.
- The HTTP request envelope does not gain a tenant field.

This avoids silently breaking existing single-tenant local deployments while making the multi-tenant boundary explicit.

## 1. Authentication hook

Existing single-tenant hooks may continue returning `True` or `False`. A successful boolean result maps to a fixed local principal with the existing ingest/read permissions. It never grants access to an arbitrary tenant.

For multi-tenant deployments, return a `Principal`:

```python
from prefetchguard_collector import Principal, create_app

def authenticate(request):
    identity = verify_credentials_and_resolve_grants(request)
    if identity is None:
        return None

    # Resolve from verified identity and server-side grants.
    # Never copy tenant_id directly from a request header/body/query.
    return Principal(
        principal_id=identity.subject,
        tenant_id=identity.authorized_tenant_id,
        permissions=frozenset(identity.collector_permissions),
    )

app = create_app(auth_hook=authenticate)
```

The supported operation permissions are `events:ingest` and `events:read`. The deployment's identity adapter is responsible for credential validation, issuer/audience/expiry checks, revocation behavior, mapping roles to permissions, and selecting a tenant from verified grants. No identity provider or token format is prescribed.

## 2. Storage backend

Existing single-tenant backends implementing the legacy `EventStore` contract continue to work in tenant `local`:

```python
def put(event_id, decision_record): ...
def query(*, limit, offset, policy_id=None, decision_result=None): ...
def health(): ...
```

They are wrapped in a local-only adapter. If a Principal resolves to any tenant other than `local`, the adapter rejects the operation. Do not mark a legacy store as tenant-aware.

For multi-tenant use, implement and explicitly expose `TenantEventStore`:

```python
tenant_scoped = True

def put(tenant_id, event_id, decision_record): ...
def query(tenant_id, *, limit, offset, policy_id=None, decision_result=None): ...
def health(): ...
```

Every query, count, aggregate, export selection, and mutation must be scoped by the authorized tenant. Enforce this in the storage layer, not only in the HTTP handler. A relational backend should use tenant-scoped uniqueness such as `(tenant_id, event_id)` and indexes beginning with `tenant_id`. Do not provide an unscoped query fallback.

## 3. Built-in SQLite migration

The built-in SQLite store automatically migrates the previous single-tenant `events` table:
- existing rows are assigned to the fixed `local` tenant;
- the new primary key is `(tenant_id, event_id)`;
- tenant/policy/time and tenant/result/time indexes are created.

Before upgrading a persistent database:
1. Stop or quiesce collector writers.
2. Take a verified backup using SQLite's online backup mechanism or the documented stopped-writer procedure.
3. Upgrade in a staging copy first.
4. Verify row counts and representative event IDs under tenant `local`.
5. Restore only from a tested backup if migration verification fails.

The SQLite store retains its previous two-argument `put(event_id, record)` and keyword-only `query(limit=..., offset=...)` call forms as local-only compatibility shims.

## 4. HTTP behavior

The event request and response shapes remain unchanged. The collector returns:
- `401 unauthorized` when authentication returns `None` or a false legacy boolean;
- `403 forbidden` when a Principal lacks the operation permission;
- `403 tenant_scope_unavailable` when a legacy storage backend is asked to serve a non-local tenant;
- `503 auth_not_configured`, `auth_unavailable`, or `auth_invalid_result` when authentication cannot safely authorize the request.

Health and readiness endpoints remain unauthenticated; readiness reports storage availability only and does not expose tenant data.

## 5. Verification before enabling multi-tenant mode

- Two principals for different tenants cannot read each other's events, totals, filters, or pages.
- The same event ID may be used in two tenants without collision.
- Caller-supplied tenant fields in the event envelope are rejected.
- Permission-denied operations do not touch storage.
- A legacy backend serves only tenant `local` and rejects every other tenant.
- Existing SQLite rows remain queryable under tenant `local` after migration.
- Embedded SDK decisions remain independent of remote identity and collector availability.

## 6. Limitations

This increment provides tenant-scoped identity context and storage isolation primitives. It does not deliver role administration, a production identity provider, token revocation integration, tenant lifecycle, export/admin authorization endpoints, HA, archival, backup/restore automation, retention/deletion guarantees, load/failure qualification, or an SLA. Those remain explicit acceptance work under #189.
