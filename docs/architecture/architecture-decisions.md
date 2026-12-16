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
**Status:** Accepted; current repository-owned qualification verified for pinned synthetic host  
**Decision:** Use Langflow as PrefetchGuard's first open-source consumer for automated synthetic integration testing. The optional server-installed guarded-retriever adapter is merged in #332; the historical 1.13.2 Docker/API integration is in #334; the current pinned 1.14.0 Docker/API qualification is in #450.  
**Rationale:** Langflow's documented component lifecycle provides a bounded host extension point that can own the actual retriever call. The repository-owned pinned container/API job adds host-level evidence beyond the generic conformance fixture in #183 without requiring an operator deployment.  
**Constraints:** Keep arbitrary flow-stored custom code disabled; use synthetic data; pin the immutable image; restrict component authoring to administrators; set `LANGFLOW_TWEAKS_POLICY=off`; require allow=exactly one invocation, deny/defer/timeout/malformed/evaluator failure=zero, retriever exception after allow=one, policy-tweak refusal=zero, and a detectable bypass sentinel. Keep core dependencies framework-neutral.  
**Current evidence:** Langflow 1.14.0 base-image index digest `sha256:d61d923ad1bc8b6f785f228b14220ff40ade9236e5b64bbf840efe9fd2edc1db`; PR #450 merged as `fcc5a5a60e0ee3fee55e27e1dad9470434aa1212`; exact PR head `7bfc158c99d29f2e74c0042a539adc2587520f30`; Docker/API acceptance run [#49317880622](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49317880622) passed. The Python 3.14 image installed all four local wheels, passed `pip check`, and exercised authenticated synthetic Flow API execution, guarded invocation behavior, policy-tweak refusal, and bypass detection. Host-triggered cancellation was subsequently added by PR #520 (merged as `22d257bcad524e93ddbb772c55dafba6781c42fa`): exact code head `8ccd85bee2576e79254c59e9826f3c36486e956a` passed Docker/API run [#49735855536](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49735855536), proving one guarded retriever invocation and one observed `asyncio.CancelledError` after the Langflow Workflow API stop request. Final PR-head CI [#49736471914](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49736471914), final-head Docker/API acceptance [#49736471924](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49736471924), and post-merge integration acceptance [#49736902165](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49736902165) also passed.  
**Historical evidence:** The earlier Langflow 1.13.2 image, PR #334, and runs #48256103289/#48256539954/#48256539945 remain historical evidence only. They are superseded as the current pinned-host baseline by PR #450.  
**Evidence boundary:** This proves only the exact 1.14.0 image digest, trusted server-installed component, tested synthetic flow, and listed cases. It does not prove arbitrary-flow global interception, compatibility with every Langflow release, an independent operator deployment, or production readiness. External pilot references #130/#131/#193 are historical optional deployment tracking, not OSS implementation, testing, documentation, packaging, or release prerequisites. No live access or provisioning is authorized. See [ADR-011](adr/adr-011-langflow-synthetic-consumer.md).

### ADR-012: Publish Python libraries through PyPI and runtime images through GHCR
**Record:** [ADR-012](adr/adr-012-pypi-python-distribution.md)  
**Status:** Accepted; release authorization superseded in part by ADR-013  
**Date:** 2026-12-13  
**Decision owner:** Repository owner  
**Related issue:** [#377](https://github.com/mojtaba-arvin/prefetchguard/issues/377)  

**Decision:** Distribute reusable Python SDKs and framework adapters through PyPI as wheels and source distributions. Keep the Collector, dashboard runtime, and other deployable container components on GHCR/OCI. PyPI installation must not become a prerequisite for container deployment. Preserve framework-neutral, dependency-free `prefetchguard-core`; publish `prefetchguard-policy` as a separate P0 package and expose its optional core-type adapter through the `[core]` extra rather than a mandatory dependency.

**Staged package adoption:**
- **P0:** `prefetchguard-core`, `prefetchguard-policy`.
- **P1:** `prefetchguard-provenance`, `prefetchguard-privacy`, `prefetchguard-langchain`, `prefetchguard-otel`, after independent build, dependency, and compatibility qualification.
- **P2:** `prefetchguard-metrics`, `prefetchguard-audit`, `prefetchguard-alerts`, `prefetchguard-langflow`, after artifact, CLI, framework, and host compatibility qualification.

**Release security:** See ADR-013 for the current exact-tag source-binding and per-project OIDC model. Use GitHub Actions OIDC Trusted Publishing with no long-lived PyPI API tokens. The `pypi` and `pypi-policy` Environments have separate protected `main`/`v*` deployment policies. No independent `release-approval` Environment or dedicated Release App is required. Gateway GH-001 dispatch and GH-014 ruleset mutation remain conditional on exact live permissions; never broaden the central App or bypass Gateway. The workflow publishes only P0 projects, refuses mismatching existing versions, and permits a retry no-op only after exact artifact filename and SHA-256 equality is verified.

**Alternatives considered:** GitHub Release assets alone do not provide the standard Python package installation experience; publishing the Collector to PyPI would conflate a deployable service with an importable library; a monolithic package would force optional integrations on core users; long-lived API-token secrets increase credential exposure and rotation burden.

**Consequences:** Users install the P0 SDKs with `pip install prefetchguard-core` and `pip install prefetchguard-policy`; users invoking the policy adapter to core types install `prefetchguard-policy[core]`. Container users continue to pull the verified Collector image from GHCR. P1/P2 distributions remain unpublished until their own gates pass. All published package metadata and artifacts must match the repository's canonical release version and MIT license.

**Security, privacy, and operations:** Core remains offline-capable and dependency-free. Optional extras are lazy and explicit. Build jobs have read-only repository access; only the publish job receives `id-token: write`. A successful CI build is repository-owned evidence, not proof of production deployment or external acceptance.

**Validation and review triggers:** The P0 distribution workflow builds wheel and sdist artifacts on Python 3.10–3.13, validates metadata, installs each artifact into isolated environments, and runs the existing package tests. Revisit this decision if package boundaries, versioning, license, publisher trust model, or runtime distribution responsibilities change.

### ADR-013: Exact-tag PyPI publication and per-project OIDC controls
**Record:** [ADR-013](adr/adr-013-pypi-release-authorization.md)  
**Status:** Accepted  
**Date:** 2026-12-13  
**Decision owner:** Repository owner  
**Related issues:** [#377](https://github.com/mojtaba-arvin/prefetchguard/issues/377), [#391](https://github.com/mojtaba-arvin/prefetchguard/issues/391)  
**Supersedes:** The release-source and release-authorization portions of ADR-012 only; the PyPI/GHCR distribution boundary and P0/P1/P2 tiers remain current.

**Decision:** Build P0 distributions from their exact existing version tag and bind workflow/source SHAs. Use separate OIDC Environments (`pypi` and `pypi-policy`) with protected `main`/`v*` deployment policies. Do not add a separate `release-approval` Environment or dedicated Release App. Use Gateway GH-001/GH-014 only when exact live permissions authorize the operation; never broaden the central App or bypass Gateway. Preserve published versions and fail closed on artifact-hash mismatches.

**Current evidence:** Stable P0 release `v1.1.2` targets exact source SHA `1ddd48d053c2a75e62960a78d68e26b6a67f287c`. Both PyPI projects' wheel/sdist hashes were verified through PyPI JSON read-back, and standalone run [#49155418332](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49155418332) passed clean installs of core, policy, and policy `[core]` with version assertions and `pip check`. The immutable v1.1.1 artifacts remain unchanged; issue #391 is complete. GH-022 qualification #5244 confirms `contents:write`, `actions:write`, and `administration:write`; Gateway GH-007/GH-008 created the tag/release and GH-001 dispatched the standalone verifier. GH-013 #5211 verifies active `protect-version-tags` ruleset ID `29419317` with no bypass. **GH-005 branch deletion is now permission-qualified for this PrefetchGuard installation:** Gateway GH-022 attestation [#6061](https://github.com/mojtaba-arvin/github-agent-gateway/issues/6061) verifies target repository ID `1477360575`, Gateway pin `c12ccf84905e40ab645cc883d153374b1e21260f`, App `6081322` / installation `189590100`, and the required grants `actions:read`, `administration:read`, `contents:write`, `issues:read`, `metadata:read`, and `pull_requests:read`. The first recorded retirement removed `feat/hf-dataset-infrastructure-engineering` at expected SHA `668244df9f896f8199d5bcef3f31d5551c666a9a` through Gateway GH-005 queue run [#49317901761](https://github.com/mojtaba-arvin/github-agent-gateway/actions/runs/49317901761) ([request #6076](https://github.com/mojtaba-arvin/github-agent-gateway/issues/6076)); this is operation evidence, not blanket authorization for other refs. GitHub's delete-ref endpoint has no atomic compare-and-delete: every further deletion requires exact-ref, exact-SHA review and explicit acknowledgement of the non-atomic race window, followed by terminal Gateway result and target read-back. Do not treat general cleanup authorization as acknowledgement of that per-ref race.

## Product and technical decisions still requiring explicit resolution

- Final repository/package layout and dependency direction: resolve in the architecture RFC issue #6.
- License choice and notices: resolved as MIT under completed issue #11; preserve the repository license notice in every published distribution.
- Exact public API and error taxonomy: resolve alongside issues #6, #8, and #9.
- Collector storage backend and deployment topology: resolve in issue #21; embedded core remains independent.
- Supported Python, TypeScript/Node, LangChain, and MCP version ranges: define from tested compatibility matrices, not guesses.
- Whether any enterprise capability belongs in a future separately scoped offering: not part of OSS v1 and requires a separate product decision.

## Change control

A proposed decision must identify affected issues, packages, schemas, docs, and migration needs. Breaking public contract changes require an explicit issue, migration path, compatibility tests, and release-note entry.
