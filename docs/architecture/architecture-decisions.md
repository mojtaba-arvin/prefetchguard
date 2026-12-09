# Architecture decision record

The normative OSS v1 architecture baseline is [Architecture RFC](architecture-rfc.md). This register captures accepted decisions; the RFC defines package boundaries, lifecycle, runtime semantics, and integration contracts.

This file is the index and current decision register for PrefetchGuard architecture. A material change requires a focused ADR under `docs/architecture/adr/` and an update to this register.

## Decision record format

Every ADR must include:
- Status: proposed, accepted, superseded, or rejected.
- Date and decision owner.
- Context and concrete problem.
- Decision and constraints.
- Alternatives considered and why they were not selected.
- Consequences, trade-offs, migration/compatibility impact.
- Security, privacy, operational, and performance implications.
- Validation evidence and review triggers.

Do not silently rewrite an accepted decision. Supersede it with a new ADR that links the previous decision and explains the change.

## Current product architecture decisions

### ADR-001: Governance layer, not a predictor
**Status:** Accepted  
**Decision:** PrefetchGuard evaluates externally generated predictive-prefetch candidates and governs whether/how they may execute. It does not train, host, or operate the prediction model.  
**Rationale:** Keeps the product composable, model-agnostic, and independently testable.  
**Consequences:** Predictor quality is an input/measurement concern, not a capability claim. SDKs accept candidate metadata and never require a model runtime.

### ADR-002: Embedded-first, optional service
**Status:** Accepted  
**Decision:** Core SDK decision and policy paths work in-process. Collector, storage, and dashboard are optional deployment components.  
**Rationale:** Governance must remain usable in constrained and offline environments and must not require a hosted control plane.  
**Consequences:** Core behavior cannot depend on network availability. Service outages must not silently change a completed governance decision.

### ADR-003: Language-neutral contracts
**Status:** Accepted  
**Decision:** Decision, outcome, policy, and provenance contracts are versioned independently of Python and TypeScript implementations. Shared fixtures define semantic compatibility.  
**Rationale:** Cross-language parity must be testable rather than assumed.  
**Consequences:** Contract changes require explicit compatibility analysis and coordinated ownership; language SDKs may not invent divergent semantics.

### ADR-004: Deterministic policy evaluation
**Status:** Accepted  
**Decision:** Policy documents use constrained YAML/JSON schemas and deterministic predicates. Arbitrary code execution, eval/exec, implicit network access, and hidden environment reads are prohibited.  
**Rationale:** Policy evaluation is part of the trust boundary.  
**Consequences:** Unsupported expressions fail closed with stable reason codes; policy version/hash and matched rules are recorded.

### ADR-005: Privacy by default
**Status:** Accepted  
**Decision:** Raw prompts, document contents, embeddings, customer data, credentials, and tool arguments/results are excluded by default. Allow-listed, bounded metadata is redacted before logs, telemetry, persistence, export, and dashboard ingestion.  
**Rationale:** Governance evidence should not require content capture.  
**Consequences:** Privacy filters are upstream of every sink. Failure to apply required redaction blocks that sink operation and is observable.

### ADR-006: Optional integrations
**Status:** Accepted  
**Decision:** Framework adapters are separate optional packages. The core SDK does not import LangChain, MCP, or vendor SDKs as mandatory dependencies.  
**Rationale:** Avoids framework lock-in and keeps core installation small.  
**Consequences:** Each adapter owns its compatibility matrix, optional dependency declarations, and isolated tests.

### ADR-007: Telemetry is not the decision authority
**Status:** Accepted  
**Decision:** Telemetry/export/storage failures are observable but do not retroactively alter an already computed allow/deny/defer decision.  
**Rationale:** Governance correctness and observability availability are distinct concerns.  
**Consequences:** Export paths are bounded and failure-isolated; dropped events must be counted where possible.

### ADR-008: Evidence before claims
**Status:** Accepted  
**Decision:** Performance, reliability, security, and compatibility statements require traceable evidence and explicit scope. Targets are never reported as measured results.  
**Rationale:** Users need to distinguish verified behavior from assumptions and plans.  
**Consequences:** Benchmark and acceptance outputs preserve raw data, environment metadata, exact commit SHA, and reproducible analysis.

### ADR-010: HA-capable collector storage architecture
**Status:** Proposed  
**Decision:** Use PostgreSQL as the first HA-capable storage target for stateless collector API replicas, with a single-region/single-writer consistency boundary; retain SQLite as the local-first default. The proposal requires tenant isolation/RLS, bounded pools/admission, idempotent writes, explicit failover/retry semantics, and measured multi-node qualification before acceptance.  
**Rationale:** PostgreSQL offers mature transactional and tenant-isolation primitives with lower adapter/operational complexity than distributed SQL as a first HA target. Shared SQLite is not a supported multi-host strategy.  
**Consequences:** PRs #279/#282/#285 provide a merged three-attempt synthetic primary/standby and two-ASGI-replica prototype; the latest exact-head run reports 18 passing cases in each of three fresh attempts, including actual post-commit ReadyForQuery loss, concurrent idempotent writes, bounded primary-outage retry, and explicit stale-standby visibility. Automated fencing/old-primary rejoin, broad client-to-database partition, managed failover/PITR, and deployment-owned resource qualification remain open under #283/#272/#276. ADR-010 remains Proposed; no production HA, SLA, RPO/RTO, or production-readiness claim is made. See [ADR-010](adr/adr-010-ha-collector-storage.md).

### ADR-009: Separate production collector operating profile
**Status:** Proposed  
**Decision:** Preserve the existing local-first single-process collector as the default. Any production-grade tenancy, RBAC, HA, archival, recovery, and capacity capabilities must be delivered as an opt-in operating profile with independent contracts and evidence. Tenant scope must derive from authenticated server-side identity and be enforced at the storage boundary.  
**Rationale:** The bounded pilot and local-first collector are not evidence of enterprise operational readiness; production complexity must not weaken embedded-first semantics or expand pilot scope.  
**Consequences:** #189 owns the threat model, design, implementation, migration, and validation. Backend, consistency, HA topology, retention defaults, and capacity targets remain unresolved until measured and reviewed. See [ADR-009](adr/adr-009-production-collector-profile.md).

### ADR-011: Langflow as the first synthetic consumer integration
**Status:** Accepted; implementation verified for pinned synthetic host  
**Decision:** Use Langflow as PrefetchGuard's first open-source consumer for automated synthetic integration testing. The optional server-installed guarded-retriever adapter is merged in #332; the pinned Docker/API integration is merged in #334.  
**Rationale:** Langflow's documented component lifecycle provides a bounded host extension point that can own the actual retriever call. The real pinned container/API job adds host-level evidence beyond the generic conformance fixture in #183 without requiring an operator deployment.  
**Constraints:** Keep arbitrary flow-stored custom code disabled; use synthetic data; pin the immutable image; restrict component authoring to administrators; set `LANGFLOW_TWEAKS_POLICY=off`; require allow=exactly one invocation, deny/defer/timeout/malformed/evaluator failure=zero, retriever exception after allow=one, policy-tweak refusal=zero, and a detectable bypass sentinel. Keep core dependencies framework-neutral.  
**Evidence:** Langflow 1.13.2 base image digest `sha256:3c08da866809d5d9f3b6825b8aec67b5b7b6011764d2677102587fc859793f5c`; exact PR head `9fe8fc260002a8ef0c2fae88390ad989268ba320`, merged main commit `36e5e9d18b8d2f44bef8ea4bc0a3b35f8e9f7059`; PR-head CI run [48256103289](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/48256103289); post-merge main CI [48256539954](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/48256539954) and cross-language acceptance [48256539945](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/48256539945).  
**Evidence boundary:** This proves only the pinned image, server-installed modules, tested synthetic flow, and listed cases. It does not qualify arbitrary deployments, prove every possible Langflow flow is guarded, or satisfy the independent operator pilot. #193 remains separate and follows written opt-in #130 and environment inventory #131. No live access or provisioning is authorized. See [ADR-011](adr/adr-011-langflow-synthetic-consumer.md).

## Product and technical decisions still requiring explicit resolution

- Final repository/package layout and dependency direction: resolve in the architecture RFC issue #6.
- License choice and notices: resolve in issue #11 before publishing distributables.
- Exact public API and error taxonomy: resolve alongside issues #6, #8, and #9.
- Collector storage backend and deployment topology: resolve in issue #21; embedded core remains independent.
- Supported Python, TypeScript/Node, LangChain, and MCP version ranges: define from tested compatibility matrices, not guesses.
- Whether any enterprise capability belongs in a future separately scoped offering: not part of OSS v1 and requires a separate product decision.

## Change control

A proposed decision must identify affected issues, packages, schemas, docs, and migration needs. Breaking public contract changes require an explicit issue, migration path, compatibility tests, and release-note entry.
