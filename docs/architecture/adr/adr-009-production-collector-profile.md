# ADR-009: Separate production collector operating profile

**Status:** Proposed  
**Date:** 2026-12-01  
**Decision owner:** Repository maintainers  
**Issue:** #189  
**Related:** #21, #109, #134, #240, #241, #262

## Context

The collector is an optional, local-first service backed by SQLite. Its documented contract explicitly excludes enterprise multi-tenancy, RBAC, high availability, archival, and SLA guarantees. The OSS architecture also requires the embedded SDK and its governance decision path to remain independent of collector/network availability.

A bounded non-production pilot (#134) needs a safe, documented collector deployment and evidence path; it does not require the collector to become an enterprise service. Treating pilot completion as proof of production operational readiness would overstate the current product boundary.

## Proposed decision

1. Preserve the existing local-first, single-process collector as the default lightweight profile.
2. Develop any production-grade operating profile as an explicitly opt-in deployment mode with its own security, tenancy, availability, retention, recovery, and capacity contracts.
3. Keep collector services optional. SDK and adapter decision/execution semantics must not depend on collector availability.
4. Derive tenant/workspace identity from an authenticated, authorized server-side principal. Never trust a caller-supplied tenant identifier as the authorization boundary.
5. Apply authorization and tenant scoping to every read, write, administrative, and export path; enforce scope at the storage boundary as well as the API boundary.
6. Keep content minimization and redaction upstream of persistence and export. Prompts, documents, embeddings, credentials, tool arguments/results, customer payloads, and PII remain excluded by default.
7. Do not select a production storage backend, consistency model, HA topology, retention default, or capacity target in this ADR. Resolve those through the threat model, deployment requirements, compatibility analysis, and measured prototypes tracked by #189.

## Alternatives considered

- **Expand the current collector in place:** rejected as the default direction because it would blur the explicit local-first contract and could impose operational complexity on existing users.
- **Make the collector mandatory or move governance into a hosted control plane:** rejected because it violates the embedded-first architecture and would couple application decisions to network/service availability.
- **Claim production readiness from the pilot runbook:** rejected because a single bounded non-production deployment does not establish multi-tenant isolation, HA, disaster recovery, or sustained capacity.

## Consequences and trade-offs

- Existing local deployments remain lightweight and retain their current operating assumptions.
- A production profile has additional implementation, operations, and support cost and must be versioned/documented independently.
- Tenant identity, authorization, retention, recovery, and availability semantics become explicit contracts that require negative and failure-path tests.
- A deployment can choose the local profile without opting into production-profile complexity.
- Compatibility and migration must be demonstrated; no existing public API may silently acquire a tenant requirement.

## Security and privacy implications

- Authentication is not authorization; every operation requires an explicit permission check.
- Tenant scope must be established from trusted identity context and applied to storage queries and mutations.
- Cross-tenant access denial, privilege escalation, token rotation/revocation, and unauthorized export require negative tests.
- Retention, deletion, backup, restore, and archival must preserve the data-minimization policy and must not introduce sensitive payload capture.
- Backpressure, bounded queues, request limits, and graceful degradation must prevent collector failure from blocking governed application operations.

## Operational implications

The production profile must define health/readiness semantics, deployment and upgrade procedures, migration/rollback, backup/restore, retention/deletion, capacity limits, alerting, and failure-domain behavior. Operational targets remain targets until measured on a documented environment. No SLA or certification is implied.

## Current implementation boundary — updated 2026-12-02

Repository-owned implementation now includes opt-in OIDC/JWKS identity, tenant grant/revocation and administration primitives, tenant-scoped SQLite/PostgreSQL stores, archive/retention primitives, and bounded local-profile recovery/capacity tests. These are separate implementation and evidence increments; they do not collectively establish a production operating profile.

PostgreSQL is the proposed first HA storage target under ADR-010, while SQLite remains the default local-first mode. PR #279 is now merged with three successful, fresh synthetic PostgreSQL primary/standby and two-ASGI-replica CI attempts; the subsequent PR #282 adds concurrent idempotency and bounded primary-outage retry coverage. All exercised cases must pass on exact-head CI, while automated fencing/old-primary rejoin, broad client-to-database partition, multi-host failover, PITR, and deployment-owned resource qualification remain unqualified. The local protocol proxy now drops PostgreSQL's post-commit ReadyForQuery acknowledgement to exercise an actual ambiguous commit, but does not qualify WAN/multi-hop failure. #241/#262 own those remaining HA gaps. Deployment-owned target-filesystem validation and sustained host capacity/soak qualification remain in #272/#276. Do not combine synthetic CI results with operator-owned evidence or imply production readiness from merged code alone.

The independent pilot authorization gates #109/#130/#131/#193 remain separate. This ADR grants no external host access, deployment authority, or pilot consent.

## Validation and review triggers

This proposal can be accepted only after #189 produces:
- a reconciled threat model and tenancy/authentication/authorization contract;
- storage and API designs with server-side tenant scoping;
- compatibility and migration analysis preserving local-first mode;
- reproducible negative tests for cross-tenant access and unauthorized operations;
- backup/restore, retention/deletion, load, and failure-injection evidence;
- documented operational limits and deployment responsibilities.

Revisit this ADR if the product boundary changes, the collector becomes mandatory, a remote control plane is proposed, or evidence shows that the local-first contract cannot be preserved.
