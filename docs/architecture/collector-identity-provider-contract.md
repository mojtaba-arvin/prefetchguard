# Collector identity-provider and authorization contract

Status: implementation contract for #189  
Applies to: opt-in production collector profile  
Compatibility: local-first profile and existing 1.x auth hooks remain local-only

## Purpose and security boundary

The collector accepts a trusted `Principal` from an injected authentication hook. That hook is an integration boundary, not an identity provider. A production deployment must connect it to a verifier that authenticates a credential and resolves tenant/workspace grants from trusted server-side identity data.

The HTTP request, event envelope, query parameters, and caller-controlled headers must never establish tenant scope or permissions. A caller may present a credential; only the configured verifier and grant resolver may derive the principal.

The collector remains optional. An identity-provider outage must fail closed for collector reads/writes without changing the application's primary request or embedded SDK governance path.

## Required authentication-provider behavior

A production provider adapter MUST:

1. Validate credential authenticity using a maintained identity library or an external trusted gateway. Do not implement cryptographic token verification with ad-hoc parsing.
2. Enforce the configured issuer, audience, allowed signing algorithms, key trust, token type, expiry, not-before, and any required client/application binding.
3. Reject missing, malformed, expired, not-yet-valid, incorrectly signed, wrong-issuer, wrong-audience, and revoked credentials.
4. Resolve a stable `principal_id` from the verified subject plus issuer namespace; do not use an unverified subject claim.
5. Resolve tenant/workspace access from server-side grants. Never accept a tenant ID, role, or permission directly from a request parameter or event payload.
6. Apply default-deny semantics when identity, grants, tenant mapping, or permission mapping is absent or ambiguous.
7. Return a `Principal` with exactly the authorized tenant scope and explicit operation permissions required for the request.
8. Bound verification and grant lookup latency. On timeout, unavailable key material, or grant-store failure, reject the collector request; do not fall back to a broader local or global principal.
9. Avoid logging credentials, bearer tokens, raw claims, customer payloads, prompts, documents, embeddings, MCP arguments/results, or PII.

The provider may be an OIDC/JWT verifier, a gateway-backed identity assertion verifier, or another reviewed mechanism. The choice is deployment-specific and must be documented with its trust assumptions.

## Authorization model

The initial collector permission vocabulary is deliberately narrow:

| Permission | Operation |
|---|---|
| `events:ingest` | Submit schema-valid decision metadata |
| `events:read` | Query decision metadata within the principal's tenant |

A future privileged operation (administration, export, retention/deletion, policy management, or diagnostics containing protected metadata) MUST introduce a distinct permission and enforce it at both the API and storage/service boundary. Do not reuse `events:read` as an implicit administrator permission.

Role names are provider-specific. The adapter maps verified roles/groups to the narrow collector permissions using an explicit allowlist. Wildcard permissions, implicit administrator roles, and unknown permission strings are rejected. A role grant does not itself select a tenant: the grant resolver must bind the verified principal to a specific tenant/workspace.

If a principal can access multiple tenants, the adapter must resolve the tenant for the current request from an independently verified, server-authorized selection mechanism. The selection must be checked against the principal's grant set on every request; a caller-supplied tenant identifier alone is never sufficient.

## Revocation, rotation, and cache semantics

The production adapter must document:

- credential lifetime and maximum accepted clock skew;
- signing-key rotation and unknown-key behavior;
- principal disablement and token/session revocation;
- role/grant changes and how quickly they take effect;
- maximum cache age for positive and negative authentication/grant results;
- invalidation behavior after role removal, tenant removal, or incident response;
- emergency credential/key rotation and operator ownership.

A stale positive cache entry must not preserve access beyond the documented revocation bound. If revocation state cannot be checked within the deployment's declared bound, the provider must fail closed rather than silently extend authorization. No universal revocation latency is claimed until it is measured and configured for the chosen provider.

## Principal and tenant isolation invariants

- `Principal.tenant_id` is server-derived from verified identity and grants.
- `Principal.permissions` contains only known, explicit operation permissions.
- Every event write and query includes the principal's tenant scope.
- Storage enforces tenant scope; API-only filtering is insufficient.
- Event idempotency is scoped by tenant and event ID.
- Legacy boolean auth hooks and legacy `EventStore` adapters remain fixed to tenant `local`; they cannot be promoted to production multi-tenant identity.
- No cross-tenant read, write, duplicate check, export, or administrative operation is permitted.

## Required verification matrix

A provider implementation is not accepted without automated tests for:

| Case | Expected behavior |
|---|---|
| Valid credential, valid tenant grant, ingest permission | Ingest allowed only in granted tenant |
| Valid credential, read-only permission, ingest request | 403; no write |
| Valid credential, ingest-only permission, query request | 403; no read |
| Expired, malformed, wrong-issuer, wrong-audience, invalid-signature credential | 401; no storage call |
| Revoked credential or disabled principal | 401; no storage call |
| Removed tenant grant or role | Access denied within documented revocation bound |
| Unknown role or permission mapping | Default deny |
| Tenant supplied only by request header/query/body | Ignored or rejected; never grants access |
| Cross-tenant event ID reuse | Isolated idempotency per tenant |
| Identity/grant service unavailable or times out | Fail closed for collector operation |
| Signing-key rotation / unknown key | Only trusted current keys accepted |
| Legacy boolean hook or legacy store with non-local tenant | Denied |

Tests must assert storage invocation counts or inspect tenant-scoped persisted state, not only HTTP status codes.

## Operational evidence required before production claims

For the selected provider and deployment, record the exact provider/library version, issuer and audience configuration identifiers (not secrets), key-discovery/rotation behavior, grant source, role mapping, revocation procedure, cache bounds, timeout/failure behavior, and sanitized test evidence.

A successful unit-test suite is not evidence of an independently operated deployment. Production-profile acceptance also requires deployment, recovery, retention, capacity, and failure evidence tracked by #189. Do not claim an SLA, certification, or production readiness from this contract alone.

## Compatibility and migration

The default ASGI environment bearer token remains a fixed single-tenant `local` profile. Existing custom boolean auth hooks and legacy stores remain local-only. A production identity adapter must return the trusted `Principal` contract and use a tenant-scoped store. Do not change the default local-first SDK or make collector availability mandatory.
