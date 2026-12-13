# Operational readiness roadmap

## Purpose and evidence boundary

This roadmap tracks work that can move PrefetchGuard toward an operator-usable, self-hosted deployment without relying on an external customer, deployment host, paid service, or third-party credential. It is an execution map, not a production-readiness declaration.

Keep three evidence classes separate:

1. **Repository-owned implementation** — code, tests, container definitions, documentation, release metadata, and CI that can be changed and validated in this repository.
2. **Repository-owned synthetic qualification** — deterministic tests and benchmarks on CI/ephemeral runners. Useful for regression and bounded engineering evidence, but not proof of a real deployment's capacity, durability, availability, or recovery objectives.
3. **Deployment-owner qualification** — tests on the actual target host, filesystem, network, PostgreSQL topology, or external application. Requires written authorization, exact target details, and evidence controlled by that deployment's owner.

A green CI run does not convert class 1 or 2 into class 3. Do not claim production readiness, an SLA, HA, compliance, RPO/RTO, zero data loss, or a successful external pilot without the corresponding independently verifiable evidence.

## Current baseline

- The SDKs remain usable as embedded libraries; the Collector and dashboard are optional operator-controlled components.
- The Collector has tenant-aware storage and principal contracts, optional OIDC/JWKS verification, a grant/revocation registry, retention and archive primitives, bounded per-process admission, readiness/liveness, and SQLite backup/restore functionality. Those capabilities do not by themselves establish that a production identity/control plane or a production operating envelope has been qualified.
- The supported local-first storage profile remains one process, one host, and local SQLite. The optional PostgreSQL implementation and repository-owned failover tests do not certify a real HA deployment.
- The dashboard is read-only and dependency-free in the browser. Its Python proxy remains development-only; the optional unprivileged Node.js production container and bounded same-origin proxy are merged in [PR #307](https://github.com/mojtaba-arvin/prefetchguard/pull/307) and [#306](https://github.com/mojtaba-arvin/prefetchguard/issues/306) is closed.
- The first-party single-node Collector Compose deployment [PR #303](https://github.com/mojtaba-arvin/prefetchguard/pull/303) is merged and [#302](https://github.com/mojtaba-arvin/prefetchguard/issues/302) is closed. This is a local single-node install path, not production-host qualification.
- The versioned Collector OCI build, protected GHCR publication workflow, digest record, and Compose image selection are merged in [PR #309](https://github.com/mojtaba-arvin/prefetchguard/pull/309); [#308](https://github.com/mojtaba-arvin/prefetchguard/issues/308) is closed. The release workflow has not published an image until an approved release branch is run. GHCR package visibility is separately owner-controlled; set it to Public after first publication before advertising anonymous pulls.

## Repository-owned work that can proceed without external authorization

These are eligible for implementation by repository contributors using code, fixtures, and CI only. They must still pass the repository's existing exact-head checks.

### R1 — Single-node Collector install path

**Completed**

**Tracking:** [#302](https://github.com/mojtaba-arvin/prefetchguard/issues/302), [PR #303](https://github.com/mojtaba-arvin/prefetchguard/pull/303).

- Merged first-party Compose deployment with loopback-only publication, required bearer-token configuration, persistent SQLite volume, non-root/read-only container hardening, readiness health, online backup/restore guidance, and synthetic persistence/authentication smoke coverage.
- The PR's exact-head Branch Naming, commit policy, Collector API Tests, and CI workflows passed before merge.
- Remaining boundary: a clean local Compose run and CI do not qualify a real deployment host, disaster recovery, HA, SLA, or RPO/RTO.

### R2 — Production-serving option for the read-only dashboard

**Completed:** [#306](https://github.com/mojtaba-arvin/prefetchguard/issues/306), [PR #307](https://github.com/mojtaba-arvin/prefetchguard/pull/307), merged as `a9627952`.

- The merged Node.js 22 container serves an explicit static-asset allowlist and proxies only `GET /v1/events`; other API paths and non-GET requests are denied.
- The proxy forwards the runtime bearer token only to the Collector, caps upstream responses at 2 MiB, enforces a five-second timeout, and returns a generic 502 for unavailable/invalid upstream responses.
- The Collector remains loopback-published and reachable by the dashboard on the internal Compose network; the dashboard is the only service published on its separate loopback port.
- The dashboard remains optional, read-only, non-root, read-only-rootfs, capability-dropped, and no-new-privileges. Exact-head tests cover routing, auth, oversized/slow/unavailable upstreams, and Compose integration.
- CI and these tests are not a penetration test or target-host qualification.

### R3 — Make operator lifecycle actions repeatable

**Verified backup export implemented:** [#317](https://github.com/mojtaba-arvin/prefetchguard/issues/317), merged by [PR #318](https://github.com/mojtaba-arvin/prefetchguard/pull/318) as `bcc37620a0ffdb2ceddfc740f5bce1e2595a7b27`. Exact PR-head checks passed.

**Guarded local restore implemented:** [#319](https://github.com/mojtaba-arvin/prefetchguard/issues/319), merged by [PR #320](https://github.com/mojtaba-arvin/prefetchguard/pull/320) as `3f63bdf0f796bcd811050456db6d9aab752da65c`. Exact PR-head checks passed.

**Restore lifecycle regression fixed:** [PR #327](https://github.com/mojtaba-arvin/prefetchguard/pull/327) merged as `7138b66abfdbbc82feece4ed5219006c9e234e6a`; it preserves the Collector's initial running/stopped state and fails closed if that state cannot be determined.

- The host-side `scripts/compose/backup.py` command uses SQLite's online backup API against the running Compose Collector, verifies the exact copied file read-only with `PRAGMA integrity_check`, and atomically publishes it without overwriting an existing destination.
- The backup command emits JSON metadata including SHA-256, byte size, page count, and SQLite user version; it uses only Python 3 standard library plus Docker Compose v2.
- The host-side `scripts/compose/restore.py` verifies the input backup before mutation, stops only the Compose Collector service, creates and verifies a retained pre-restore snapshot, stages and checks the replacement before publication, and attempts to restore the original service state after success or failure.
- Backup/restore tests and the Compose operator guide cover the local workflow. PRs #318, #320, and #327 passed their exact-head required checks.
- These are local operator lifecycle helpers. They are not target-filesystem fault qualification, off-host disaster recovery, a filesystem fault test, or RPO/RTO evidence. Deployment-specific filesystem recovery testing is outside the PrefetchGuard product scope and is left to the deployment owner's storage tooling.

### R4 — Close release and image-consumption gaps

**Completed:** [#308](https://github.com/mojtaba-arvin/prefetchguard/issues/308), [PR #309](https://github.com/mojtaba-arvin/prefetchguard/pull/309), merged as `ee07ec76`.

- The merged release workflow builds and validates the Collector image without registry credentials in PR CI, and publishes version/source-SHA tags only after the existing protected release gates.
- BuildKit SBOM and provenance attestations are attached to the OCI image; the GitHub Release receives a JSON record with source revision and immutable digest.
- Existing version and source-SHA tags are checked for matching revision and digest before reuse; partial or mismatched tag sets fail closed.
- Compose supports an explicit prebuilt image pin while preserving the local-build default. Upgrade, rollback, and digest verification are documented.
- A release must still be run on an approved release branch before an image exists. GHCR package visibility must be set to Public by an authorized package owner before anonymous pulls are advertised; until then, package access is required.

### R5 — Operator security and data-lifecycle hardening

**Existing ownership:** the completed retention/archive increments and merged Compose/dashboard controls are preserved in the historical record of [#189](https://github.com/mojtaba-arvin/prefetchguard/issues/189). The future production Collector profile is deferred under [#364](https://github.com/mojtaba-arvin/prefetchguard/issues/364), not an active Langflow or OSS v1 dependency. No separate implementation issue is justified by the current evidence. Reopen this area only for a specific uncovered control with an independently testable acceptance criterion; do not duplicate token, archive, retention, or container-hardening work.

The remaining external responsibilities are documented in the relevant operator runbooks. They are not claims of a deployed identity provider, host-level secret management, or compliance certification.

### R6 — Failure and capacity evidence

**Repository-owned baseline completed:** #207 and #211 synthetic reliability increments, the merged Compose persistence/restore checks, and the exact-head OCI PR's capacity and disposable PostgreSQL fault-injection CI all provide bounded repository-owned evidence. These tests are not deployment-owner qualification.

No additional synthetic workstream is opened without a demonstrated actionable regression. Deployment-owner filesystem recovery, host capacity/soak, and managed PostgreSQL HA qualification are not PrefetchGuard product deliverables; the related Issues #272, #276, and #283 are closed as not planned. Use the storage, infrastructure, and database provider's operational tooling when those qualifications are needed. Do not convert hosted-runner measurements into target-host capacity, SLA, HA, or RPO/RTO promises.

### R7 — P0 Python package distribution and publication

**Status: PARTIALLY PUBLISHED; NOT COMPLETE.** Tracking: [#377](https://github.com/mojtaba-arvin/prefetchguard/issues/377), follow-up [#391](https://github.com/mojtaba-arvin/prefetchguard/issues/391), [release readiness](../release/readiness.md), and ADR-013.

- The P0 `prefetchguard-core==1.1.1` and `prefetchguard-policy==1.1.1` artifacts were uploaded in run [#49135355618](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49135355618). Read-only verification [#49138508236](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49138508236) matched both published artifact hash sets and passed clean installation/import of both base packages.
- The same verifier failed the policy `[core]` extra check because immutable tag `v1.1.1` predates the extra now present on `main`. Preserve the existing tag and PyPI files; do not overwrite 1.1.1. A new unused patch version is required and is tracked in #391.
- The per-project OIDC Environments (`pypi`, `pypi-policy`) passed their workflow deployment-policy checks. GH-013 read-back [#5211](https://github.com/mojtaba-arvin/github-agent-gateway/issues/5211) verified active `protect-version-tags` ruleset 29419317 for `refs/tags/v*`, blocking updates and deletion with `current_user_can_bypass: never`.
- GH-022 qualification [#5100](https://github.com/mojtaba-arvin/github-agent-gateway/issues/5100) qualifies GH-001 dispatch and GH-014 ruleset operations. The central installation grants `contents:read`, not `contents:write`; GH-007/GH-008 tag and release creation therefore remain blocked. Do not broaden the all-repository App or bypass Gateway.
- P1/P2 Python distributions remain deferred. The Collector and dashboard remain OCI/GHCR components; do not publish runtime images to PyPI.

This is repository-owned packaging and release evidence only. It does not establish an external production deployment, SLA, HA, compliance, or customer acceptance.

## Repository-owned acceptance path — no external operator required

OSS implementation, tests, documentation, release preparation, and engineering-quality acceptance are repository-owned activities. They do **not** require written consent, access to a third-party host, or an independent operator. The following evidence path is already present in the repository and can be run/repeated by contributors and CI:

1. **Framework-neutral contract:** keep the synthetic guarded-retriever conformance tests as the fast contract layer. Allow must invoke the wrapped retriever exactly once; deny/defer/malformed/evaluator failure must invoke it zero times.
2. **Pinned consumer integration:** run the Docker/API acceptance in `tests/integration/langflow` against the immutable Langflow 1.13.2 image digest and the reviewed server-installed component. The CI-only test overlay verifies allow/deny/defer/timeout/malformed/evaluator failure, retriever exception, policy-tweak refusal, and a separately counted bypass sentinel. The reproducible self-hosted image is under `deploy/langflow`.
3. **Comparative behavior evaluation:** use `benchmarks/experiments` and the deterministic ERP fixture to replay the same workload through no-prefetch, ungoverned-prefetch, and governed-prefetch arms. Preserve precision/recall, unused-prefetch and outcome-observed rates, policy blocks, fixture-estimated resource costs, and measured local evaluator latency with denominators and missing outcomes visible.
4. **Decision-path performance:** use `benchmarks/performance` to compare the canonical policy evaluator with its no-op baseline over fixed rule-count profiles. Treat the 5% overhead and 1,000 decisions/second values as targets, not pass criteria or guarantees.
5. **Evidence integrity:** retain raw observations, exact workload/configuration/dependency hashes, source SHA, environment, commands, sample accounting, analysis code, and machine-readable summaries in immutable evidence bundles. Validate bundles with `benchmarks/validation/validate_result_bundle.py`; never overwrite earlier results.
6. **CI qualification:** run the relevant contract, Langflow Docker/API, comparative-evaluation, performance-smoke, and evidence-validation workflows on the exact PR head SHA. A queued or skipped workflow is not a pass; path-filtered workflows run when their declared paths change.

This is the alternative route to repeatable engineering results without depending on an external party. It is not a substitute for live-host evidence and must not be described as proof of production retrieval latency, host capacity, availability, HA, SLA, compliance, or RPO/RTO. Existing completed R1–R6 and Langflow work is preserved; do not open duplicate synthetic work merely to restate already-covered scenarios. Add new tests only for a demonstrated, actionable gap.

## Optional independent Langflow/RAG pilot — post-completion only

The independent pilot is a separate, optional validation outcome. It is **not** an OSS v1 completion, release, or engineering-quality gate. No written operator opt-in is needed to build, test, document, package, release, or improve PrefetchGuard within this repository.

The existing pilot issues remain useful only if an actual independent operator later volunteers to validate a specific deployment:

| Existing issue | Purpose if an external pilot is pursued | Boundary |
| --- | --- | --- |
| [#130](https://github.com/mojtaba-arvin/prefetchguard/issues/130) | Record the actual operator's authorization and bounded scope | Required only before accessing or instrumenting that operator's environment |
| [#131](https://github.com/mojtaba-arvin/prefetchguard/issues/131) | Inventory the authorized target environment | Optional pilot preparation; not product implementation |
| [#193](https://github.com/mojtaba-arvin/prefetchguard/issues/193) | Qualify the exact deployed Langflow retrieval paths | Optional deployment-specific acceptance; not OSS release acceptance |
| [#109 and #134–#141](https://github.com/mojtaba-arvin/prefetchguard/issues/109) | Track a separately authorized external RAG/MCP pilot and its raw evidence | Optional post-completion outcome only |

Authorization remains mandatory before accessing, provisioning, or instrumenting someone else's environment. It does not restrict repository-owned synthetic testing or delivery. Do not claim that a live independent pilot occurred unless its actual target evidence exists.

The production Collector profile [#364](https://github.com/mojtaba-arvin/prefetchguard/issues/364) remains deferred post-v1 work, separate from the current OSS completion path. Deployment-owner filesystem, capacity/soak, and PostgreSQL HA qualification are not OSS v1 deliverables. Do not reopen or duplicate already-merged tenant, identity, retention, archive, and synthetic reliability increments.

## Execution order

1. **Repository-owned OSS delivery and acceptance:** continue implementation, tests, docs, packaging, and release using repository fixtures, pinned integrations, reproducible benchmarks, and exact-head CI. No external operator dependency.
2. **Maintain existing evidence:** rerun the pinned Langflow acceptance when its image, adapter, or package inputs change; run comparative/performance harnesses when their code or methodology changes; retain immutable evidence bundles.
3. **Optional independent pilot:** pursue #130 → #131 → #193 only if an independent operator volunteers and grants authorization. This path cannot block OSS completion or release.
4. **Release-owner operational action:** GHCR package visibility must be set appropriately by an authorized package owner after first Collector image publication before anonymous pulls are advertised.

## Change control

- Keep each implementation slice in its own issue/branch/PR when it has independent acceptance criteria.
- Do not broaden an in-progress issue with unrelated product features; create a focused follow-up and cross-link it.
- Do not weaken existing CI, skip failing tests, bypass branch protections, or merge against stale successful checks.
- Report exact branch head SHA and exact-head check status. Distinguish passed, queued, failed, skipped, and not run.
- Update this roadmap when an issue is created, merged, closed, or when external authorization changes; do not treat this document as a substitute for issue state.
