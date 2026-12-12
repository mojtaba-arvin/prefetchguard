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
- These are local operator lifecycle helpers. They are not target-filesystem fault qualification, off-host disaster recovery, a filesystem fault test, or RPO/RTO evidence; deployment-owner recovery qualification remains #272.

### R4 — Close release and image-consumption gaps

**Completed:** [#308](https://github.com/mojtaba-arvin/prefetchguard/issues/308), [PR #309](https://github.com/mojtaba-arvin/prefetchguard/pull/309), merged as `ee07ec76`.

- The merged release workflow builds and validates the Collector image without registry credentials in PR CI, and publishes version/source-SHA tags only after the existing protected release gates.
- BuildKit SBOM and provenance attestations are attached to the OCI image; the GitHub Release receives a JSON record with source revision and immutable digest.
- Existing version and source-SHA tags are checked for matching revision and digest before reuse; partial or mismatched tag sets fail closed.
- Compose supports an explicit prebuilt image pin while preserving the local-build default. Upgrade, rollback, and digest verification are documented.
- A release must still be run on an approved release branch before an image exists. GHCR package visibility must be set to Public by an authorized package owner before anonymous pulls are advertised; until then, package access is required.

### R5 — Operator security and data-lifecycle hardening

**Existing ownership:** [#189](https://github.com/mojtaba-arvin/prefetchguard/issues/189), its completed retention/archive increments, and the merged Compose/dashboard controls. No separate implementation issue is justified by the current evidence. Reopen this area only for a specific uncovered control with an independently testable acceptance criterion; do not duplicate token, archive, retention, or container-hardening work.

The remaining external responsibilities are documented in the relevant operator runbooks. They are not claims of a deployed identity provider, host-level secret management, or compliance certification.

### R6 — Failure and capacity evidence

**Repository-owned baseline completed:** #207 and #211 synthetic reliability increments, the merged Compose persistence/restore checks, and the exact-head OCI PR's capacity and disposable PostgreSQL fault-injection CI all provide bounded repository-owned evidence. These tests are not deployment-owner qualification.

No additional synthetic workstream is opened without a demonstrated actionable regression. Deployment-owned measurements remain [#272](https://github.com/mojtaba-arvin/prefetchguard/issues/272), [#276](https://github.com/mojtaba-arvin/prefetchguard/issues/276), and [#283](https://github.com/mojtaba-arvin/prefetchguard/issues/283). Do not convert hosted-runner measurements into target-host capacity, SLA, HA, or RPO/RTO promises.

## Work that is not unblocked by repository access alone

These issues already exist and must remain gated by the real owner of the target environment. Do not create synthetic substitutes or mark them complete without target evidence.

| Existing issue | Required external input/evidence | Current boundary |
| --- | --- | --- |
| [#272 SQLite target-filesystem recovery](https://github.com/mojtaba-arvin/prefetchguard/issues/272) | Written authorization, exact target filesystem/host details, target-owned recovery drill and results | Not authorized / not run |
| [#276 deployment-host capacity and soak](https://github.com/mojtaba-arvin/prefetchguard/issues/276) | Written authorization, host/resource profile, representative workload, sustained target measurements | Not authorized / not run |
| [#283 PostgreSQL HA/fencing/PITR](https://github.com/mojtaba-arvin/prefetchguard/issues/283) | Approved topology, operator authorization, fencing and failover/PITR evidence from the target | Not authorized / not run |
| [#130/#131 pilot consent and environment](https://github.com/mojtaba-arvin/prefetchguard/issues/130) / [#131](https://github.com/mojtaba-arvin/prefetchguard/issues/131) | Actual operator's written opt-in and completed environment inventory | No affirmative opt-in recorded |
| [#193 exact Langflow deployment boundary](https://github.com/mojtaba-arvin/prefetchguard/issues/193) | Exact independently operated deployment and guarded-retriever evidence | Blocked on deployment-specific evidence |
| [#109 and #134–#141 external pilot](https://github.com/mojtaba-arvin/prefetchguard/issues/109) | Authorized external RAG/MCP operator, agreed scope, deployment access controlled by that operator, raw evidence and report | No external pilot may be inferred from local demos |

The production Collector profile umbrella [#189](https://github.com/mojtaba-arvin/prefetchguard/issues/189) remains open for its complete acceptance criteria. Do not reopen or duplicate its already-merged tenant, identity, retention, archive, and synthetic reliability increments. Use its current issue history as the detailed implementation/evidence ledger.

## Execution order

1. **Review R3/R5 only for concrete uncovered lifecycle/security gaps** — reuse the merged backup, archive, grant, Compose, dashboard, and OCI controls rather than creating duplicate work.
2. **Keep R6 bounded** — preserve the completed synthetic baseline and CI evidence; do not turn benchmark results into host-capacity promises.
3. **Resume external qualification only when authorized** — #272/#276/#283 and the pilot issues remain independently gated. An approved release owner must also set GHCR package visibility appropriately after the first image publication.

## Change control

- Keep each implementation slice in its own issue/branch/PR when it has independent acceptance criteria.
- Do not broaden an in-progress issue with unrelated product features; create a focused follow-up and cross-link it.
- Do not weaken existing CI, skip failing tests, bypass branch protections, or merge against stale successful checks.
- Report exact branch head SHA and exact-head check status. Distinguish passed, queued, failed, skipped, and not run.
- Update this roadmap when an issue is created, merged, closed, or when external authorization changes; do not treat this document as a substitute for issue state.
