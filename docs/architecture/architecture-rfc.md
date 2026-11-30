# Architecture RFC: PrefetchGuard OSS v1

**Status:** Proposed for implementation baseline  
**Issue:** #6  
**Decision owner:** Repository maintainers  
**Scope:** Package boundaries, data/control planes, lifecycle, runtime semantics, trust boundaries, and integration contracts.

## 1. Purpose and non-goals

PrefetchGuard is an embedded-first governance boundary around candidate prefetch actions produced by an external predictor. It validates metadata, evaluates a deterministic policy, records a decision, delegates an allowed action to an adapter, accepts an outcome, and emits privacy-filtered evidence.

It does not train, host, or select predictors; fetch resources itself; replace a retrieval stack; or make telemetry/storage availability a condition for a completed policy decision.

This RFC fixes architecture and dependency direction. Exact field-level decision, policy, and provenance schemas remain owned by Issues #8–#10.

## 2. System context and lifecycle

\`\`\`mermaid
flowchart TD
  P[External predictor] -->|candidate metadata| S[SDK boundary]
  S --> V[Contract validation]
  V --> E[Deterministic policy evaluator]
  E -->|allow / deny / defer| D[Decision record]
  D --> A[Optional execution adapter]
  A --> O[Outcome: hit / miss / unused / failed / cancelled / unknown]
  D --> PR[Provenance builder]
  O --> PR
  D --> R[Privacy filter]
  O --> R
  PR --> R
  R --> T[Optional telemetry exporter]
  R --> C[Optional collector / storage]
  C --> Q[Optional query API / dashboard]
\`\`\`

### Required paths and failure behavior

| Scenario | Required behavior |
|---|---|
| Valid candidate, policy allows | Emit allow decision; caller/adapter may execute; record outcome when known. |
| Policy denies | Emit deny with stable reason code; do not invoke execution adapter. |
| Policy defers | Emit defer with reason; caller retains control over retry/reevaluation. |
| Budget exhausted | Deny or defer according to explicit policy action; never silently exceed budget. |
| Candidate/schema invalid | Reject before policy evaluation; return typed validation error; do not execute. |
| Adapter fails | Preserve the allow decision; record failed/unknown outcome and adapter error category without sensitive exception text. |
| Telemetry/export fails | Preserve decision and application result; surface bounded exporter failure/drop counters. |
| Collector/storage fails | Do not retroactively alter decision; report delivery failure and retain/retry only under an explicitly configured bounded queue. |

A failure must never be converted into an allow. A missing outcome is represented as missing/unknown, not inferred as success.

## 3. Planes and trust boundaries

### Data plane
The in-process SDK, contract validation, policy evaluation, decision/outcome lifecycle, adapter invocation boundary, provenance construction, and privacy filtering. It must remain usable without a network connection or service process.

### Control/operations plane
Policy distribution (when an integrator chooses to add it), optional collector, persistence, query API, dashboard, alerting, and administrative deployment configuration. These components observe and manage the data plane; they are not required to make an in-process decision.

### Trust boundaries
1. Predictor output is untrusted input. Validate shape, bounds, identifiers, and timestamps.
2. Policy documents are untrusted configuration. Parse constrained YAML/JSON only; no executable expressions, eval/exec, remote includes, or implicit environment/network reads.
3. Adapters cross into application/framework/resource code. Pass only the minimum validated metadata and explicit execution context.
4. Telemetry, collector, storage, and dashboard are separate sinks. Redact and bound data before crossing each boundary.
5. Dashboard/API input is untrusted; authenticate/authorize deployments that expose it and apply request/resource limits.

Raw prompts, document contents, embeddings, credentials, tool arguments/results, and customer payloads are prohibited by default. See the privacy and threat-model contract in Issue #7.

## 4. Package boundaries and dependency direction

The repository is a monorepo, but runtime packages remain independently installable.

| Package / area | Responsibility | May depend on |
|---|---|---|
| Shared schemas and fixtures | Versioned language-neutral contracts | JSON Schema/spec tooling only |
| Python core SDK | Typed candidate/decision/outcome lifecycle | Shared contract artifacts; standard library |
| TypeScript core SDK | Equivalent lifecycle semantics | Shared contract artifacts; platform-neutral runtime APIs |
| Python policy package | Constrained parsing, validation, deterministic evaluation | Python core contract types; schema artifacts |
| Python provenance package | Provenance graph construction/validation/export | Shared schemas; core identifiers |
| Privacy package | Allow-list, redaction, bounded metadata | Shared contract types |
| OTel exporter | Translate approved events/metrics to OTel | Privacy-filtered event interface; optional OTel dependency |
| LangChain adapter | Framework callback/middleware integration | Core SDK; optional LangChain dependency |
| MCP middleware | MCP lifecycle integration | Core SDK; optional MCP SDK |
| Collector/API | Receive, validate, persist, query event batches | Versioned wire schemas; storage interface |
| Dashboard | Render API-provided operational views | Query API only |
| Benchmarks/examples | Reproducible workloads and integration examples | Public package interfaces only |

Dependency rules:
- Core SDKs must not import framework adapters, OTel SDKs, collector, dashboard, databases, or predictor implementations.
- Adapters depend inward on public core interfaces; core never imports an adapter.
- Policy/provenance/privacy components depend on shared contracts, not on transport or storage.
- Exporters depend on a narrow event interface and optional backend SDKs.
- Collector and dashboard depend on wire/API contracts, not internal SDK implementation details.
- No cyclic imports. Optional integrations must not be imported at core package import time.

## 5. Runtime and API semantics

- Provide synchronous APIs as the baseline. Async entry points are explicit and semantically equivalent; do not hide event-loop creation or block an existing loop.
- The policy evaluator is pure with respect to external state: no network, filesystem, database, clock, or environment reads. Time and identifiers are supplied through explicit injectable providers at the lifecycle boundary.
- A policy evaluation is deterministic for the same normalized candidate, policy version, and evaluation context.
- Adapter execution is caller-controlled and separated from evaluation. The SDK must not start background prefetch work implicitly.
- Export is best-effort and bounded. Export failures are surfaced separately and cannot rewrite the decision.
- Batch/queue behavior, if added, must have explicit limits, overflow behavior, shutdown flushing semantics, and observable drops.

## 6. Identifiers, time, and correlation

- Every decision, candidate, adapter action, outcome, and provenance node has a stable opaque identifier with documented uniqueness scope.
- SDKs accept caller-supplied IDs/providers for deterministic tests and distributed correlation. A UUID-compatible representation is recommended; ordering must not be inferred from an ID.
- Timestamps use RFC 3339 UTC with explicit timezone (Z) and documented precision. Preserve source event time separately from ingestion/observation time.
- Correlation fields link candidate → decision → action → outcome → provenance and are propagated through adapters and telemetry where privacy policy permits.
- Missing correlation is explicit; never fabricate parent links or outcomes.

## 7. Error taxonomy

Public errors are typed and stable by category:
- ValidationError: malformed or out-of-range input/contract.
- PolicyError: invalid policy or unsupported policy construct.
- EvaluationError: evaluator could not produce a valid result.
- AdapterError: integration/execution failure, categorized without leaking raw payloads.
- ProvenanceError: invalid or incomplete graph when strict validation is requested.
- PrivacyError: required redaction/allow-list operation failed.
- ExportError: telemetry/export delivery failed.
- StorageError: collector persistence/query operation failed.

Errors expose stable machine-readable codes and safe bounded metadata. Human-readable messages are not API identifiers. Unknown fields and unknown enum values follow the relevant versioned schema policy; unsupported safety-critical values fail closed.

## 8. Versioning and compatibility

- Version decision, policy, provenance, and wire schemas independently from package release versions.
- Additive optional fields may be backward-compatible only when validators explicitly allow them. Removing/renaming fields, changing units, enum meaning, default behavior, or precedence is breaking.
- SDKs publish a compatibility matrix against schema versions and runtimes based on tested evidence.
- Shared fixtures are the semantic parity suite for Python and TypeScript.
- Breaking changes require a migration note, compatibility tests, and an explicit deprecation window where feasible.
- Consumers must reject unsupported major schema versions; they must not silently reinterpret them.

## 9. Deployment topology

Default topology is embedded: application → SDK → policy evaluation → adapter. Exporter, collector, storage, API, and dashboard are optional sidecars/services. Core evaluation must work offline and must not require control-plane reachability.

A deployment that enables remote policy delivery or telemetry transport owns authentication, authorization, TLS, retry budgets, queue bounds, retention, deletion, and operational monitoring. Those choices do not change the core decision semantics.

## 10. Concurrency and issue ownership

| Issue | Contract/ownership | Parallelization rule |
|---|---|---|
| #7 | Threat model and privacy requirements | Draft independently; reconcile before schema finalization. |
| #8 | Decision/outcome schema and fixtures | Owns decision contract; coordinate identifiers and error codes with #6. |
| #9 | Policy schema and evaluation semantics | Depends on decision semantics; no implementation assumptions before contract review. |
| #10 | Provenance graph/schema | Depends on decision identifiers and lifecycle; can draft in parallel. |
| #11 | Repo layout, packaging, CI | Bootstrap can proceed; final layout and package metadata reconcile with this RFC. |
| #12–#17 | Runtime packages | Start only after the relevant contracts and bootstrap are merged. |
| #18–#23 | Integrations and surfaces | Depend on stable core interfaces and their respective service contracts. |
| #24–#28 | Operations/evaluation | Depend on stable event, policy, workload, and deployment contracts. |
| #29–#33 | Release gates | May prepare independently; final acceptance depends on integrated system evidence. |

Shared schema, root configuration, public exports, and workflow files have one nominated owner per change. Independent package work may proceed while unrelated CI is running, but no dependent PR merges against a provisional contract.

## 11. Acceptance and review triggers

This RFC is accepted when:
- Lifecycle and all required failure paths above are represented in architecture diagrams and tests.
- Package dependency direction and ownership are reflected in repository layout.
- Issues #7–#10 have reconciled contracts without conflicting semantics.
- README links to this RFC and unresolved material decisions have tracked owners.

Revisit this RFC if the project adds remote policy authority, mandatory service deployment, predictor execution, new data classes, cross-process consistency requirements, or breaking public API semantics.
