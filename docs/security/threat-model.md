# Threat model and security requirements

**Status:** Reconciled with [Architecture RFC](../architecture/architecture-rfc.md)  
**Issue:** #7  
**Scope:** SDKs, policy documents, adapters, telemetry, collector, storage, API, dashboard, and offline deployments.

## 1. Security objectives

1. Prevent an invalid, ambiguous, stale, or disallowed candidate from causing an execution.
2. Keep sensitive content out of decision records, logs, telemetry, fixtures, and dashboards by default.
3. Preserve the integrity and correlation of decisions, outcomes, and provenance.
4. Bound CPU, memory, input size, queue growth, retries, and storage consumption.
5. Make failures observable without exposing payloads or secrets.
6. Keep embedded governance decisions independent of remote service availability.

This document describes engineering controls. It is not a security certification, legal opinion, or guarantee that the implementation is vulnerability-free.

## 2. System assets and security properties

| Asset | Security property | Examples |
|---|---|---|
| Policy document and version | Integrity, authenticity where distributed, deterministic interpretation | Rule set, hash, version |
| Candidate and decision metadata | Confidentiality, integrity, boundedness | Resource reference, confidence, budget |
| Correlation identifiers | Integrity, privacy, controlled linkability | Candidate/decision/action/outcome IDs |
| Provenance and audit records | Integrity, completeness, controlled retention | Decision lineage, timestamps |
| Credentials and signing keys | Confidentiality, rotation, least privilege | API tokens, signing keys |
| Collector/storage | Availability, tenant isolation where deployed, integrity | Event batches, indexes |
| Dashboard/API | Authentication, authorization, input safety | Queries, filters, exports |
| Build/release artifacts | Integrity and provenance | Packages, containers, SBOM, signatures |

## 3. Actors and trust assumptions

- **Application integrator:** configures policy and connects adapters; may misconfigure access or logging.
- **External predictor:** supplies candidate metadata; treated as untrusted even when operated by the same organization.
- **Policy author/distributor:** can change allow/deny behavior; policy integrity must be protected.
- **Adapter/framework code:** executes within application trust context and may expose unexpected payloads/errors.
- **Telemetry consumer/operator:** can access operational records; access should be least-privilege.
- **Remote attacker:** may submit malformed candidates, policy documents, API requests, or oversized batches.
- **Compromised dependency/build actor:** may alter code or artifacts in the supply chain.
- **Insider with storage/API access:** may inspect, export, alter, or delete retained evidence.

Assume host process and operating system are trusted for embedded mode. PrefetchGuard cannot defend secrets from a fully compromised host process or malicious code already executing with equivalent privileges.

## 4. Trust boundaries and data flows

1. Predictor → SDK: validate all fields, bounds, enums, identifiers, and timestamps.
2. Policy source → parser/evaluator: constrain syntax and size; reject unknown safety-critical semantics; no executable expressions or remote includes.
3. SDK → adapter: pass only required metadata and explicit context; adapter execution is a separate step.
4. SDK → logs/exporter: redact and bound before serialization or callbacks.
5. Exporter → collector: authenticate transport, validate schema/version, enforce payload and rate limits.
6. Collector → storage: validate before durable commit; isolate credentials and access; apply retention/deletion policy.
7. API → dashboard/export: authenticate, authorize, validate query parameters, and prevent cross-tenant access in multi-tenant deployments.

## 5. Threat analysis

| Threat | Impact | Required mitigations | Residual risk |
|---|---|---|---|
| Malformed or oversized candidate | Crash, resource exhaustion, parser confusion | Strict schema validation, byte/depth/count limits, bounded strings, timeouts where applicable | Host-level resource exhaustion remains possible |
| Prompt/document content smuggled in metadata | Sensitive data leakage | Allow-list fields, default-deny unknown sensitive fields, nested redaction, safe error formatting | Integrators may separately log raw input |
| Malicious policy expression or remote include | Code execution, data exfiltration, nondeterminism | Constrained YAML/JSON schema, no eval/exec, no custom expression runtime, no network/filesystem resolution | Malicious authorized policy can still deny legitimate work |
| Policy tampering or rollback | Unauthorized allow/deny changes | Version/hash, authenticated distribution where used, monotonic version/rollback controls in distributor | Local trusted operator can intentionally change policy |
| Adapter misuse or exception leakage | Unauthorized action, secret leakage | Explicit adapter boundary, least metadata, typed error categories, sanitized exception data | Adapter code runs with application privileges |
| Forged or replayed telemetry | False audit trail, duplicate events | Authenticated transport, event IDs, bounded deduplication/replay window, provenance links | Offline collectors may have delayed detection |
| Storage/API abuse | Data disclosure, corruption, denial of service | Authn/authz, tenant scoping, parameterized queries, quotas, request limits, backup controls | Misconfigured deployment can expose data |
| Queue/retry amplification | Memory/disk exhaustion, downstream overload | Bounded queues, retry budgets, backoff, drop counters, explicit overflow policy | Sustained outage may cause evidence loss |
| Dependency or artifact compromise | Arbitrary code execution | Lockfiles, pinned build inputs, dependency scanning, SBOM, signed provenance where available | Scanner coverage and upstream compromise limitations |
| Clock skew or missing outcomes | Misleading lineage | UTC timestamps, separate event/ingest time, explicit unknown state, clock diagnostics | Distributed clocks cannot be perfectly synchronized |
| Unauthorized dashboard export | Sensitive operational metadata disclosure | Least privilege, scoped export, audit export actions, redacted defaults | Authorized users can still misuse accessible metadata |

## 6. Required security controls

### Input and policy
- Validate at every public boundary; do not rely on TypeScript types or Python annotations as runtime validation.
- Set explicit maximum sizes, nesting depth, list lengths, string lengths, and numeric ranges.
- Reject unsupported policy operators and safety-critical unknown values.
- Never evaluate arbitrary code or resolve implicit external references.
- Hash normalized policy content and retain the policy version used for each decision.

### Privacy and logging
- Use explicit field allow-lists; unknown fields are excluded from sinks by default.
- Redact before logs, telemetry callbacks, persistence, export, and dashboard ingestion.
- Bound exception text and remove credentials, headers, query secrets, and content-like fields.
- Never log raw request bodies by default.
- Keep high-cardinality identifiers opt-in and pseudonymize where correlation requirements permit.

### Transport, storage, and API
- Use TLS for remote transport; authenticate producers and consumers.
- Apply authorization at every API/export operation and tenant scope at query time where multi-tenancy is deployed.
- Enforce payload, batch, request, query, and retention limits.
- Commit durable storage before acknowledging accepted batches.
- Protect secrets through deployment secret managers or equivalent secure configuration; never commit them.
- Define backup, deletion, and key-rotation procedures for each deployment.

### Availability and integrity
- Bound retries, queues, concurrency, and time spent on parsing/evaluation.
- Expose dropped, rejected, delayed, and failed event counts.
- Do not silently rewrite decisions when telemetry or storage fails.
- Preserve raw measurement artifacts and checksums for evaluation outputs.
- Keep package and container build inputs reproducible and reviewable.

## 7. Residual risks and deployment responsibilities

- Embedded mode inherits the host process, filesystem, and operating-system security posture.
- A malicious or compromised adapter can misuse application privileges.
- Metadata can remain sensitive even after content redaction; integrators must classify resource references and identifiers.
- Remote policy distribution, collector, storage, and dashboard deployments require deployment-specific identity, access, retention, backup, and incident-response controls.
- No single library setting can guarantee legal compliance or prevent all data leakage from surrounding application code.

## 8. Review triggers

Reassess this threat model when adding new data fields, remote policy authority, multi-tenant storage, new adapters, authentication modes, retention behavior, or a new deployment topology. Material accepted changes require a linked ADR and updated tests.


## 9. Production collector profile threat-model supplement (Issue #189)

This section applies only to the proposed opt-in production operating profile in [ADR-009](../architecture/adr/adr-009-production-collector-profile.md). It does not change the default local-first collector's current capabilities or imply that the production profile is implemented.

### 9.1 Security principals and identity boundary

The production profile must distinguish:
- **Ingestion principal:** may submit bounded, schema-valid telemetry for explicitly authorized workspace(s).
- **Reader principal:** may query only the workspace(s) granted by server-side authorization.
- **Operator principal:** may perform deployment and health operations but receives no implicit permission to read event payloads or export data.
- **Administrator principal:** may grant/revoke roles and manage retention/deployment settings; administrative privilege must not silently bypass auditability.
- **Service principal:** represents collector-to-storage or collector-to-exporter communication and is scoped to the minimum required operations.

Authentication establishes a principal; authorization determines its allowed operations and workspace scope. A client-supplied tenant/workspace ID is a selector, never proof of membership. The server must resolve the authenticated principal's grants and reject absent, ambiguous, expired, or revoked authorization. Unauthenticated and unrecognized principals fail closed.

### 9.2 Additional assets and trust boundaries

| Asset / boundary | Threat | Required control and evidence |
|---|---|---|
| Principal identity and role grants | Forged identity, stale grant, privilege escalation | Verified issuer/audience/expiry and revocation semantics; default-deny role mapping; negative tests for expired, revoked, malformed, and insufficiently privileged identities |
| Workspace/tenant boundary | Cross-tenant read/write, confused deputy, caller-controlled scope | Derive permitted scope from server-side grants; scope every storage read, mutation, list, aggregate, and export; negative cross-tenant tests at API and storage layers |
| Administrative control plane | Unauthorized role, retention, or configuration changes | Separate administrative permission; immutable actor/action/target audit metadata; prevent self-escalation and unauthorized grant changes |
| Service-to-storage identity | Overbroad database credentials or lateral movement | Dedicated least-privilege service identity, secret rotation, network restrictions, and credential-free logs |
| Backup and archive | Backup leakage, stale deleted data, unauthorized restore | Encrypt and access-control backups; document retention/deletion propagation and restore authorization; test that restore does not widen workspace access |
| Export and deletion | Cross-workspace export or incomplete deletion | Reauthorize each export; bind export job to immutable authorized scope; deletion workflow tracks primary, index, and archive copies with verifiable completion state |
| Availability boundary | Noisy tenant, queue exhaustion, retry amplification | Per-principal/workspace quotas where justified, global resource bounds, fair scheduling, bounded retries, and observable rejection/drop counters |

### 9.3 Required invariants

1. **No ambient tenant authority:** tenant/workspace scope is never accepted solely from request data, headers, query parameters, or event metadata.
2. **Complete mediation:** every API operation and storage access path performs authorization; list, count, search, aggregate, export, administrative, and background-job paths are included.
3. **Storage-layer scoping:** repository/storage interfaces require an authorized scope value or an explicit privileged system operation. An API-only filter is insufficient.
4. **Default deny:** missing identity, unknown role, unknown workspace, invalid token, revoked grant, authorization-service failure, and malformed scope must not grant access.
5. **No privilege inheritance by convenience:** operator, service, and administrator identities do not gain payload-read/export rights unless explicitly granted.
6. **Auditable administration:** role grants, revocations, retention changes, export requests, restore operations, and privileged access are recorded with actor, action, target, time, and outcome; audit records themselves are protected from ordinary mutation.
7. **Deletion semantics are explicit:** define deletion from primary storage, indexes, caches, exports, and backups; where immediate physical erasure is not possible, document bounded expiry and the residual-data window.
8. **Availability isolation:** one tenant's traffic or failure cannot cause unbounded resource use or bypass another tenant's quotas; overload behavior is explicit and observable.
9. **Local-first compatibility:** these controls belong to the opt-in remote/production profile and must not make embedded SDK decisions depend on remote identity, storage, or control-plane reachability.
10. **Data minimization remains invariant:** production operation does not authorize collecting prompts, documents, embeddings, credentials, tool arguments/results, customer payloads, or PII.

### 9.4 Threat scenarios and mandatory negative tests

| Scenario | Expected secure behavior | Required test evidence |
|---|---|---|
| Principal A requests workspace B by changing a path/query/header ID | Reject without disclosing whether B exists | Cross-workspace GET/list/search/export tests |
| Principal A submits an event claiming workspace B | Reject or bind to A's server-authorized workspace according to an explicit ingestion contract; never trust the event field | Ingestion spoofing tests and persisted-record inspection |
| Reader attempts write, role grant, retention change, or restore | Reject | Per-operation role matrix tests |
| Operator attempts payload query/export without grant | Reject; health operations remain available | Separation-of-duties tests |
| Grant is revoked while a long-running export is queued | Recheck authorization before execution or bind to a documented short-lived authorization lease | Revocation race test |
| Authorization provider is unavailable | Fail closed for protected operations; do not silently use cached unbounded grants | Dependency-failure tests with bounded cache semantics |
| Background aggregation omits workspace scope | Query must be rejected by storage contract or remain scoped to an authorized workspace | Storage-level invariant tests |
| Backup from workspace A is restored into B | Preserve original scope or reject; never merge data across tenants implicitly | Backup/restore isolation test |
| Deletion is requested while an export/archive is pending | Prevent new exports and track deletion through every defined retention tier | Deletion/export race test |
| One workspace exhausts quota or floods retries | Apply bounded per-scope and global limits; preserve other scopes' service budget | Noisy-neighbor and retry-amplification tests |

### 9.5 Decisions intentionally unresolved

This threat-model supplement does not choose an identity provider, token format, policy engine, database, tenancy partitioning model, consistency level, HA topology, backup technology, retention duration, or numeric capacity/SLO target. Those decisions require deployment requirements, threat analysis, compatibility review, and measured prototypes. Do not present an implementation target as measured operational evidence.

### 9.6 Evidence required before accepting this supplement

- A reviewed principal/role/operation matrix and trust-boundary diagram.
- API and storage interfaces that make authorized workspace scope explicit.
- Negative tests for all mandatory scenarios above, including direct storage-layer access.
- Demonstrated revocation, deletion, backup/restore, and noisy-neighbor behavior.
- Compatibility tests proving local-first SDK decisions do not require remote identity or collector availability.
- A deployment-specific threat review; this document alone is not a security certification.
