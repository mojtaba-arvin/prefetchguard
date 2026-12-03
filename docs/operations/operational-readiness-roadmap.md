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
- The dashboard is read-only and dependency-free in the browser, but its documented Python proxy is a development server, not a production reverse proxy.
- A first-party single-node Compose deployment is being added under [#302](https://github.com/mojtaba-arvin/prefetchguard/issues/302) and [PR #303](https://github.com/mojtaba-arvin/prefetchguard/pull/303). It is not yet merged or runtime-qualified at the time this roadmap was authored.

## Repository-owned work that can proceed without external authorization

These are eligible for implementation by repository contributors using code, fixtures, and CI only. They must still pass the repository's existing exact-head checks.

### R1 — Finish the single-node Collector install path

**Tracking:** [#302](https://github.com/mojtaba-arvin/prefetchguard/issues/302), [PR #303](https://github.com/mojtaba-arvin/prefetchguard/pull/303).

- Complete the Compose smoke test for startup, readiness, unauthenticated denial, authenticated synthetic ingestion, and persistence across container recreation.
- Verify loopback-only publication, required token configuration, non-root execution, read-only root filesystem, dropped capabilities, no-new-privileges, bounded writable paths, and persistent named-volume behavior.
- Keep backup/restore instructions explicit about offline copies and the fact that a local same-disk backup is not disaster recovery.
- Acceptance: exact-head Collector API workflow and all required repository gates pass; a clean Docker/Compose run succeeds. CI is synthetic qualification only.

### R2 — Provide a production-serving option for the read-only dashboard

**Tracking:** [#306](https://github.com/mojtaba-arvin/prefetchguard/issues/306).

Do not duplicate existing dashboard feature work.

- Inspect the dashboard's actual browser/API contract and current development proxy before selecting the serving topology.
- Add a reproducible containerized production serving path that serves static assets and proxies only the required read-only Collector endpoint over a private Compose network.
- Preserve the bearer token boundary: never bake a token into an image, static asset, browser bundle, build argument, or logs. Do not introduce a public Collector listener as a shortcut.
- Add automated tests for same-origin routing, allowed methods/paths, upstream failure behavior, header handling, and absence of write/admin routes.
- Document the dashboard as optional and read-only; do not silently make it mandatory for Collector use.
- Acceptance: clean Compose build/start, browser/API contract tests, security configuration tests, and exact-head CI. This does not constitute a penetration test.

### R3 — Make operator lifecycle actions repeatable

**Proposed work; inspect existing Collector admin/recovery commands first and extend rather than duplicate them.**

- Define a small operator workflow for status/readiness, backup, restore validation, upgrade preflight, and safe shutdown.
- Ensure destructive actions require explicit paths/confirmation and never overwrite an existing backup or restore target silently.
- Provide machine-readable success/failure output with non-secret diagnostics; never print tokens, event payloads, or sensitive metadata.
- Add tests for interrupted operations, invalid paths, corrupt backups, and preservation of the original database.
- Acceptance: all lifecycle paths are executable from the documented container/local profile and covered by deterministic tests.

### R4 — Close release and image-consumption gaps

**Proposed work; build on the existing release metadata and offline bundle workflows.**

- Define how users consume a versioned Collector image: immutable version tags, provenance metadata, checksums/SBOM association, and a documented upgrade/rollback policy.
- Add image build validation to CI without requiring registry credentials. Keep publication a separate protected release action.
- Ensure Compose can use a released image by immutable version while retaining a documented local-build option.
- Add a clean-environment install smoke test for the published/offline distribution contract when an artifact exists.
- Acceptance: exact-tag build metadata and artifact checks pass; no mutable `latest` tag is presented as a reproducible deployment pin.

### R5 — Operator security and data-lifecycle hardening

**Proposed work; coordinate with #189 and existing storage/security contracts.**

- Review secret-file permissions and token rotation/replacement procedures for local Compose; avoid exposing secrets in process output or diagnostics.
- Document and test retention defaults, backup ownership, archive/export authorization, deletion semantics, and restore-time deletion protection as one operator lifecycle.
- Add negative tests for accidental payload/credential logging and ensure diagnostics remain metadata-only.
- Review container filesystem permissions, writable paths, health checks, graceful shutdown, and least-privilege settings against the actual image.
- Acceptance: tests cover the security invariants; docs distinguish implemented controls from operator responsibilities.

### R6 — Improve repository-owned failure and capacity evidence

**Related:** #189 and its synthetic qualification history; deployment-owned measurement remains #276.

- Extend deterministic fault injection for slow/read-only/full storage, dependency outages, process termination, and overload recovery where it reveals an actionable regression.
- Add bounded, reproducible soak/concurrency tests with explicit workload, duration, runner class, and metric definitions.
- Preserve raw machine-readable artifacts and report percentiles, errors, resource use, and data-integrity checks.
- Acceptance: repeatable CI evidence with exact commit SHA and stated limits. Never convert hosted-runner numbers into deployment capacity promises.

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

1. **Finish R1** — fix and pass the existing Compose PR before building on top of it.
2. **Start R2** — add production dashboard serving as a separate, optional deployment increment.
3. **Advance R3 and R5** — operator lifecycle and security hardening, reusing existing admin/storage primitives.
4. **Advance R4** — make the image/distribution path reproducible after the runtime contract stabilizes.
5. **Advance R6** — add only failure tests that provide actionable regression protection; retain exact workload and runner boundaries.
6. **Resume external qualification only when authorized** — #272/#276/#283 and the pilot issues remain independently gated.

## Change control

- Keep each implementation slice in its own issue/branch/PR when it has independent acceptance criteria.
- Do not broaden an in-progress issue with unrelated product features; create a focused follow-up and cross-link it.
- Do not weaken existing CI, skip failing tests, bypass branch protections, or merge against stale successful checks.
- Report exact branch head SHA and exact-head check status. Distinguish passed, queued, failed, skipped, and not run.
- Update this roadmap when an issue is created, merged, closed, or when external authorization changes; do not treat this document as a substitute for issue state.
