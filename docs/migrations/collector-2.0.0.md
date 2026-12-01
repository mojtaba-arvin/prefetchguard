# Collector 2.0.0 migration: tenant-scoped authentication and storage

**Applies to:** `prefetchguard-collector` 2.0.0  
**Related:** Issue #189, PR #192  
**HTTP API:** The event envelope and `/v1/events` wire shape remain 1.0.0. This is a breaking Python integration/storage contract change.

## Why this is a major package version

Collector 1.x accepted boolean authentication-hook results and exposed an `EventStore` interface without tenant scope. That model cannot safely support tenant isolation: a caller-controlled tenant field or API-only filter is not an authorization boundary.

Collector 2.0.0 requires a trusted `Principal` and makes tenant scope mandatory on every storage write and query. Existing custom authentication hooks and custom storage backends must be migrated before upgrading.

## 1. Migrate authentication hooks

Before (1.x):

```python
def authenticate(request):
    return verify_bearer_token(request)
```

After (2.0.0):

```python
from prefetchguard_collector import Principal, create_app

def authenticate(request):
    identity = verify_bearer_token_and_resolve_grants(request)
    if identity is None:
        return None

    # tenant_id must come from verified identity and server-side grants,
    # never directly from an untrusted request header/query/body field.
    return Principal(
        principal_id=identity.subject,
        tenant_id=identity.authorized_tenant_id,
        permissions=frozenset(identity.collector_permissions),
    )

app = create_app(auth_hook=authenticate)
```

The hook may be synchronous or asynchronous. Return `None` for unauthenticated callers. A non-`Principal` result is a configuration error and fails closed. The supported operation permissions are:
- `events:ingest`
- `events:read`

The deployment's identity adapter is responsible for credential validation, issuer/audience/expiry checks, revocation behavior, mapping roles to permissions, and selecting a tenant from verified grants. The collector does not prescribe an identity provider or token format.

## 2. Migrate custom storage backends

Before (1.x):

```python
def put(event_id, decision_record): ...
def query(*, limit, offset, policy_id=None, decision_result=None): ...
```

After (2.0.0):

```python
def put(tenant_id, event_id, decision_record): ...
def query(tenant_id, *, limit, offset, policy_id=None, decision_result=None): ...
```

Every query, count, aggregate, export selection, and mutation must be scoped by the supplied authorized tenant. Enforce this in the storage layer, not only in the HTTP handler. Use a composite uniqueness constraint on `(tenant_id, event_id)` so event IDs can be reused by different tenants without cross-tenant collision. Do not provide an unscoped query fallback.

## 3. Migrate existing SQLite data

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

No tenant ID is added to the event envelope. The server derives tenant scope from the authenticated Principal.

## 4. HTTP behavior

The event request and response shapes remain unchanged. The collector now returns:
- `401 unauthorized` when the authentication hook returns `None`;
- `403 forbidden` when the authenticated Principal lacks the operation permission;
- `503 auth_not_configured`, `auth_unavailable`, or `auth_invalid_result` when authentication cannot safely authorize the request.

Health and readiness endpoints remain unauthenticated; readiness reports storage availability only and does not expose tenant data.

## 5. Rollout and rollback

- Deploy 2.0.0 to a staging environment with a tested identity adapter and a migrated copy of the database.
- Verify that two tenant principals cannot read each other's events, including totals, filters, pagination, and reused event IDs.
- Verify ingestion spoofing is rejected and permission-denied operations do not touch storage.
- Verify the local default token maps only to tenant `local`.
- Roll back by restoring the pre-upgrade database backup and redeploying the prior 1.x package. Do not point a 1.x binary at a 2.0.0 database; the 1.x schema and 2.0.0 composite tenant key are not a supported downgrade path.

## 6. Limitations

This migration provides tenant-scoped identity context and storage isolation primitives. It does not by itself deliver role administration, a production identity provider, token revocation integration, tenant lifecycle, export/admin authorization endpoints, HA, archival, backup/restore automation, retention/deletion guarantees, load/failure qualification, or an SLA. Those remain explicit acceptance work under #189.
