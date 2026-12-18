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
- The versioned Collector OCI build, protected GHCR publication workflow, digest record, and Compose image selection are merged in [PR #309](https://github.com/mojtaba-arvin/prefetchguard/pull/309); [#308](https://github.com/mojtaba-arvin/prefetchguard/issues/308) is closed. The published Collector image at immutable digest `sha256:2571c99288c37384e62db571632fc868714a5f3e984e496015dd9e8770db5190` is anonymously pullable: exact-head CI run [#49361105355](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49361105355) passed the unauthenticated `collector-published-image` check, and [Issue #464](https://github.com/mojtaba-arvin/prefetchguard/issues/464) is closed. PRs [#466](https://github.com/mojtaba-arvin/prefetchguard/pull/466) and [#467](https://github.com/mojtaba-arvin/prefetchguard/pull/467) record the implementation and roadmap/release evidence; this verifies anonymous access to the exact published digest, not a new image publication or production deployment.

- Pull-request validation now uses fail-closed exact base-to-head path routing. Lint, security, branch/commit policy, and the stable `required` gate remain always-on; product and adapter suites run only when selected, and the P0 Python artifact matrix is limited to P0 inputs. Stale P0 qualification runs are cancelled on newer commits. See [the CI change matrix](../engineering/ci-change-matrix.md) and [issue #470](https://github.com/mojtaba-arvin/prefetchguard/issues/470) for exact-head routing evidence.

## Repository-owned work that can proceed without external authorization

### Langflow 1.14.0 consumer qualification

**Completed:** [#447](https://github.com/mojtaba-arvin/prefetchguard/issues/447), [PR #450](https://github.com/mojtaba-arvin/prefetchguard/pull/450), merged as `fcc5a5a60e0ee3fee55e27e1dad9470434aa1212`.

- The merged Dockerfile and acceptance script pin the official multi-platform index digest `sha256:d61d923ad1bc8b6f785f228b14220ff40ade9236e5b64bbf840efe9fd2edc1db`.
- Exact PR head `7bfc158c99d29f2e74c0042a539adc2587520f30` passed the Docker/API acceptance workflow [#49317880622](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49317880622). The Python 3.14 base image built successfully, all four local PrefetchGuard wheels installed, `pip check` passed, and the authenticated synthetic flow verified the guarded invocation matrix, policy-tweak refusal, and bypass sentinel.
- The qualification applies only to this exact image digest and synthetic flow. It is not a claim about arbitrary Langflow versions, every flow topology, an external operator deployment, or production readiness.
- Langflow 1.13.2 remains in historical release notes as the previous baseline; 1.14.0 is now the repository's tested pinned host image.
- **Host-triggered cancellation validated:** [Issue #519](https://github.com/mojtaba-arvin/prefetchguard/issues/519) and [PR #520](https://github.com/mojtaba-arvin/prefetchguard/pull/520) add a CI-only async retriever and exercise Langflow 1.14.0 Workflow API background stop. Exact code head `8ccd85bee2576e79254c59e9826f3c36486e956a` passed Docker/API acceptance [run #49735855536](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49735855536): the job reached `cancelled`, the retriever was invoked once, and it observed one `asyncio.CancelledError`. This is evidence for the pinned image and tested synthetic flow only.

### R8 — Workflow YAML and Gateway dispatch validation

**Completed:** [#451](https://github.com/mojtaba-arvin/prefetchguard/issues/451), [PR #452](https://github.com/mojtaba-arvin/prefetchguard/pull/452), merged as `a24228d6da1cc7b8abf9d2b39ba7afb974b0a3ef`.

- Restore the existing `.github/scripts/validate_workflow_yaml.py` invocation in the schema CI job after installing the pinned PyYAML dependency.
- Exact PR head `5a7246737485045d1e65f3b9c90de83371b15ee9` passed workflow run [#49317743189](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49317743189), including the workflow YAML and Gateway `gateway_request_id`/run-name contract checks.
- No workflow definition was weakened or skipped; the repair restores execution of the validator already maintained on main.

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
- The published Collector image is available anonymously from GHCR at immutable digest `sha256:2571c99288c37384e62db571632fc868714a5f3e984e496015dd9e8770db5190`. PR [#466](https://github.com/mojtaba-arvin/prefetchguard/pull/466) removed GHCR credentials and `packages: read` from the published-image installation check; exact-head CI run [#49361105355](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49361105355) passed every job, including `collector-published-image`, which completed the anonymous pull and hardened runtime, authentication, readiness, SQLite online-backup, and persistent-volume recreation checks.
- [Issue #464](https://github.com/mojtaba-arvin/prefetchguard/issues/464) is completed and closed. Anonymous access is verified by the exact-digest unauthenticated pull in the PR CI; the workflow no longer requires `GHCR_TOKEN` or `packages: read`.

### R5 — Operator security and data-lifecycle hardening

**Existing ownership:** the completed retention/archive increments and merged Compose/dashboard controls are preserved in the historical record of [#189](https://github.com/mojtaba-arvin/prefetchguard/issues/189). The future production Collector profile is deferred under [#364](https://github.com/mojtaba-arvin/prefetchguard/issues/364), not an active Langflow or OSS v1 dependency. No separate implementation issue is justified by the current evidence. Reopen this area only for a specific uncovered control with an independently testable acceptance criterion; do not duplicate token, archive, retention, or container-hardening work.

The remaining external responsibilities are documented in the relevant operator runbooks. They are not claims of a deployed identity provider, host-level secret management, or compliance certification.

### R6 — Failure and capacity evidence

**Repository-owned baseline completed:** #207 and #211 synthetic reliability increments, the merged Compose persistence/restore checks, and the exact-head OCI PR's capacity and disposable PostgreSQL fault-injection CI all provide bounded repository-owned evidence. These tests are not deployment-owner qualification.

No additional synthetic workstream is opened without a demonstrated actionable regression. Deployment-owner filesystem recovery, host capacity/soak, and managed PostgreSQL HA qualification are not PrefetchGuard product deliverables; the related Issues #272, #276, and #283 are closed as not planned. Use the storage, infrastructure, and database provider's operational tooling when those qualifications are needed. Do not convert hosted-runner measurements into target-host capacity, SLA, HA, or RPO/RTO promises.

### R7 — P0 Python package distribution and publication

**Status: COMPLETE for P0 release v1.1.2.** Tracking: [#377](https://github.com/mojtaba-arvin/prefetchguard/issues/377), follow-up [#391](https://github.com/mojtaba-arvin/prefetchguard/issues/391), [release readiness](../release/readiness.md), and ADR-013.

- PR [#395](https://github.com/mojtaba-arvin/prefetchguard/pull/395) aligned all version-coupled Python/npm manifests, lockfile roots, runtime constants, dashboard metadata, Langflow package pins, and canonical release metadata at `1.1.2`, while keeping contract version `1.0.0` unchanged. It merged to `main` as `1ddd48d053c2a75e62960a78d68e26b6a67f287c` after the exact-head checks passed.
- A pull-request PyPI preflight confirmed that `1.1.2` was unused for both P0 projects before the release tag was created. The policy manifest declares `prefetchguard-policy[core]` as `prefetchguard-core>=1.1.2,<2`; metadata validation now rejects a missing or mismatched extra.
- Gateway GH-022 requalification [#5244](https://github.com/mojtaba-arvin/github-agent-gateway/issues/5244) verified the target App's `contents:write`, `actions:write`, and `administration:write` grants. GH-007 created protected annotated tag `v1.1.2` targeting the exact source SHA above; GH-008 created and published the stable GitHub Release.
- Publish workflow run [#49153888375](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49153888375) uploaded both P0 wheel/sdist pairs through the separate `pypi` and `pypi-policy` OIDC Environments and verified exact PyPI JSON API file hashes. Its immediate pip install ran before the Simple index propagated 1.1.2.
- PR [#396](https://github.com/mojtaba-arvin/prefetchguard/pull/396) added bounded Simple-index retries. A later publish retry [#49154739940](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49154739940) failed closed because a fresh build did not reproduce the already-published artifact hashes; it performed no upload and overwrote nothing.
- PR [#397](https://github.com/mojtaba-arvin/prefetchguard/pull/397) added a separate read-only verifier. Gateway GH-001 dispatched it from protected `main`; run [#49155418332](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49155418332) installed `prefetchguard-core==1.1.2`, `prefetchguard-policy==1.1.2`, and `prefetchguard-policy[core]==1.1.2` in clean environments, asserted both import versions, and passed `pip check`.
- P1/P2 Python distribution qualification and the protected OIDC publisher implementation are complete under [Issue #532](https://github.com/mojtaba-arvin/prefetchguard/issues/532). [PR #539](https://github.com/mojtaba-arvin/prefetchguard/pull/539) merged the publisher at main SHA `39ac44db6547c6ed69d8ba2109b7157ea7d630cf`; exact-head CI [#50272676938](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/50272676938) passed all eight P1/P2 builds, package tests, clean artifact installs, extras, and pinned Langflow 1.14.0 Docker/API acceptance. The formerly missing GH-001 registration is now complete: [Gateway issue #8721](https://github.com/mojtaba-arvin/github-agent-gateway/issues/8721) closed after [PR #541](https://github.com/mojtaba-arvin/prefetchguard/pull/541) registered only `.github/workflows/publish-optional-python.yml` on protected `main`, with required `release_tag` and Gateway-injected `gateway_request_id`; the existing P0 publisher routes remain unchanged. Current main `bb5fdd7dc32916960f8b22df3f8c3a92bd8fefb8` passed CI run [#50290651324](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/50290651324), including the required gate, all eight P1/P2 distribution qualification, and pinned Langflow Docker/API acceptance. Publication has not been dispatched because all eight per-project PyPI Trusted Publisher mappings in Environment `pypi` remain unverified. No publication is claimed until the mappings are confirmed, GH-001 is dispatched through the configured Gateway, exact PyPI wheel/sdist SHA-256 read-back succeeds, and clean public-index installs pass. The Collector and dashboard remain OCI/GHCR components; do not publish runtime images to PyPI.

This is repository-owned packaging and release evidence only. It does not establish an external production deployment, SLA, HA, compliance, or customer acceptance.
## Repository-owned acceptance path — no external operator required

OSS implementation, tests, documentation, release preparation, and engineering-quality acceptance are repository-owned activities. They do **not** require written consent, access to a third-party host, or an independent operator. The following evidence path is already present in the repository and can be run/repeated by contributors and CI:

1. **Framework-neutral contract:** keep the synthetic guarded-retriever conformance tests as the fast contract layer. Allow must invoke the wrapped retriever exactly once; deny/defer/malformed/evaluator failure must invoke it zero times.
2. **Pinned consumer integration:** run the Docker/API acceptance in `tests/integration/langflow` against the immutable Langflow 1.14.0 base-image index digest `sha256:d61d923ad1bc8b6f785f228b14220ff40ade9236e5b64bbf840efe9fd2edc1db` and the reviewed server-installed component. Exact PR #450 head passed the authenticated synthetic API matrix, policy-tweak refusal, and separately counted bypass sentinel in [run #49317880622](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49317880622). The reproducible self-hosted image is under `deploy/langflow`.
3. **Comparative behavior evaluation:** use `benchmarks/experiments` and the deterministic ERP fixture to replay the same workload through no-prefetch, ungoverned-prefetch, and governed-prefetch arms. Preserve precision/recall, unused-prefetch and outcome-observed rates, policy blocks, fixture-estimated resource costs, and measured local evaluator latency with denominators and missing outcomes visible.
4. **Decision-path performance:** use `benchmarks/performance` to compare the canonical policy evaluator with its no-op baseline over fixed rule-count profiles. Treat the 5% overhead and 1,000 decisions/second values as targets, not pass criteria or guarantees.
5. **Evidence integrity:** retain raw observations, exact workload/configuration/dependency hashes, source SHA, environment, commands, sample accounting, analysis code, and machine-readable summaries in immutable evidence bundles. Validate bundles with `benchmarks/validation/validate_result_bundle.py`; never overwrite earlier results.
6. **CI qualification:** run the relevant contract, Langflow Docker/API, comparative-evaluation, performance-smoke, and evidence-validation workflows on the exact PR head SHA. A queued or skipped workflow is not a pass; path-filtered workflows run when their declared paths change.

This repository-owned acceptance path is the complete OSS delivery path; it requires no external operator, live pilot, or written opt-in. It is not proof of production retrieval latency, host capacity, availability, HA, SLA, compliance, or RPO/RTO. Existing completed R1–R8 and Langflow work is preserved; do not open duplicate synthetic work merely to restate already-covered scenarios. Add new tests only for a demonstrated, actionable gap.

## External deployment boundary

No independent Langflow/RAG pilot, operator opt-in, external host inventory, or written consent is required for repository-owned OSS implementation, synthetic testing, documentation, packaging, release, or engineering-quality acceptance. The former external-pilot issues (#130, #131, #193, #109, and #134–#141) are not part of the active OSS completion path; do not pursue them as product work or release gates.

This project will not access, provision, or instrument a third-party environment as part of this roadmap. If a separate external deployment is explicitly requested in the future, it is outside product-delivery scope and requires authorization from that environment's owner before any access. That condition does not restrict repository-owned work.

The production Collector profile [#364](https://github.com/mojtaba-arvin/prefetchguard/issues/364) remains deferred post-v1 work, separate from the current OSS completion path. Deployment-owner filesystem, capacity/soak, and PostgreSQL HA qualification are not OSS v1 deliverables. Do not reopen or duplicate already-merged tenant, identity, retention, archive, and synthetic reliability increments.

## Execution order

1. **Repository-owned OSS delivery and acceptance:** continue implementation, tests, docs, packaging, and release using repository fixtures, pinned integrations, reproducible benchmarks, and exact-head CI. No external operator dependency.
2. **Maintain existing evidence:** rerun the pinned Langflow acceptance when its image, adapter, or package inputs change; run comparative/performance harnesses when their code or methodology changes; retain immutable evidence bundles.
3. **Collector image access evidence — completed:** the published GHCR digest is publicly pullable without credentials, verified by the exact-digest anonymous pull in [run #49361105355](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49361105355). Keep this evidence current if the published image digest or installation workflow changes; do not describe the check as a fresh release or deployment qualification.

## Governance evidence reconciliation — 2026-12-15

**Completed:** [Issue #486](https://github.com/mojtaba-arvin/prefetchguard/issues/486), [PR #487](https://github.com/mojtaba-arvin/prefetchguard/pull/487), merged as `5c0dca72761989e95f47450c0f378f2fa0c1d0bb`.

- ADR-011 and the architecture decision register now identify the pinned Langflow 1.14.0 image digest `sha256:d61d923ad1bc8b6f785f228b14220ff40ade9236e5b64bbf840efe9fd2edc1db`, PR #450, and exact Docker/API acceptance run #49317880622 as current evidence. Langflow 1.13.2 / PR #334 remain historical.
- ADR-013 and release readiness now record the current Gateway GH-022 qualification [#6506](https://github.com/mojtaba-arvin/github-agent-gateway/issues/6506) and successful GH-005 deletion [#6536](https://github.com/mojtaba-arvin/github-agent-gateway/issues/6536) / queue run [#49506706817](https://github.com/mojtaba-arvin/github-agent-gateway/actions/runs/49506706817).
- The superseded Langflow documentation branch was deleted after exact-SHA and content-preservation checks. The complete target branch inventory contains only protected `main`.
- GitHub's delete-ref endpoint does not provide atomic compare-and-delete. Every future deletion still requires exact-ref and expected-SHA review, a per-ref race-window acknowledgement, terminal Gateway evidence, and target read-back.

This is documentation/evidence reconciliation only. It does not change product capabilities, package versions, published artifacts, permissions, or production-readiness claims. The production Collector profile remains deferred post-v1 under #364.

## Gateway and branch-lifecycle reconciliation — 2026-12-16

### Gateway alignment and authorization

- [PR #508](https://github.com/mojtaba-arvin/prefetchguard/pull/508) merged the target's Gateway configuration and Skill lock alignment at `0.1.0-dev.24`, source SHA `02f80f6c40089e7689b4e470c49b1b3289a13084`; target `main` remained at `02945e9ba0d01777785fb809413a65632cbf67e9`.
- [GH-022 #6834](https://github.com/mojtaba-arvin/github-agent-gateway/issues/6834) verified the configured pin and target App installation. [GH-022 #6841](https://github.com/mojtaba-arvin/github-agent-gateway/issues/6841) verified the full GH-005 permission set: `contents:write`, `administration:read`, `pull_requests:read`, `issues:read`, and `actions:read`; installation ID `189590100`.
- Multi-ref authorization was recorded in closed [Gateway authorization #6842](https://github.com/mojtaba-arvin/github-agent-gateway/issues/6842), binding the exact target, `main` SHA, reviewed refs, expected ref SHAs, and `DELETE` dispositions.

### Terminal branch dispositions

- `chore/issue-undefined-align-gateway-skill-lock` at `ccd718549abbc8e13f1c859aef80313637124a14`: deleted through [GH-005 request #6845](https://github.com/mojtaba-arvin/github-agent-gateway/issues/6845) ([Apply run](https://github.com/mojtaba-arvin/github-agent-gateway/actions/runs/49705023791)). Its only changed path was already identical on `main`; the corresponding work was preserved by merged PR #508.
- `docs/issue-502-langflow-host-evidence` at `83ed1c0eca2a52b6645af8dba92b949096629740`: the first request [#6847](https://github.com/mojtaba-arvin/github-agent-gateway/issues/6847) failed closed before mutation because the exact compare response exceeded the 1 MB cap. No ref was deleted by that attempt. The complete tree audit found a 3-entry/1-leaf branch tree versus a 717-entry/529-leaf default tree, zero branch-only or differing leaf blobs, and an identical blob for `docs/integrations/ecosystem-integration-strategy.md` (`95cdffff6dd47fab4711d4cd450acec62b699174`). All paths absent from the stale branch remained on `main`; there was no unique content to preserve.
- The GH-005 response-size defect was fixed under reopened [Gateway issue #3959](https://github.com/mojtaba-arvin/github-agent-gateway/issues/3959) and merged by [Gateway PR #6866](https://github.com/mojtaba-arvin/github-agent-gateway/pull/6866) at `dbf29308d9dcac00829600ee92e6491fa004d718). The fix retains the 1 MB cap, routes only the exact oversized compare GET through bounded tree-only inspection, and returns typed `LIFECYCLE_EVIDENCE_INCOMPLETE` failures when that proof cannot complete.
- The remaining ref was then deleted by single-ref retry [GH-005 request #6867](https://github.com/mojtaba-arvin/github-agent-gateway/issues/6867) ([Apply run](https://github.com/mojtaba-arvin/github-agent-gateway/actions/runs/49706538409)). The terminal result reported `comparison_mode=tree_only`, `tree_lookup_count=7`, `changed_path_count=1`, `changed_paths_preserved=true`, `unique_content_discarded=false`, complete branch/issue/workflow inventories, successful expected-SHA guard, and read-after-delete verification.

### Post-cleanup inventory and policy clarification

- **Pre-PR #510 observation:** after both earlier deletions, target `main` remained protected at `02945e9ba0d01777785fb809413a65632cbf67e9`. The only remaining non-default ref at that historical read-back was the active documentation task branch `docs/issue-509-refresh-gateway-branch-lifecycle-evidence`, tied to then-open Issue #509; the target had zero open PRs at that point. The branch was expected to merge through the normal PR path.
- **Post-PR #510 verification — 2026-12-16:** PR #510 merged to `main` as `5cbfc6b60b00dacb0ce74fe79c5beeb2d8c5da32`, closing Issue #509. The subsequent complete live branch inventory contains only protected `main` at that SHA, and the live open-PR inventory is empty. The PR head branch was automatically deleted; no non-default branch remains.
- The open `bootstrap:state` Issue #482 remains untouched; it is authored by `github-actions[bot]` and is the machine-state index excluded by the exact GH-005 policy. Production Collector profile #364 remains deferred. No operator-consent, external-pilot, or deployment requirement was introduced.
- **Batch race acknowledgement correction:** the 2026-12-15 wording about per-ref acknowledgement is superseded for multi-ref cleanup. Current GH-005 requires one closed, actor-matched `gateway-authorization:v1` record to bind the complete ref/SHA/disposition set and acknowledge the non-atomic ref-delete race once per batch. Each child operation still performs its own immediate SHA preflight and read-after-delete verification. A single-ref operation may omit batch fields.

## Change control

- Keep each implementation slice in its own issue/branch/PR when it has independent acceptance criteria.
- Do not broaden an in-progress issue with unrelated product features; create a focused follow-up and cross-link it.
- Do not weaken existing CI, skip failing tests, bypass branch protections, or merge against stale successful checks.
- Report exact branch head SHA and exact-head check status. Distinguish passed, queued, failed, skipped, and not run.
- Update this roadmap when an issue is created, merged, closed, or when external authorization changes; do not treat this document as a substitute for issue state.


## Changelog reconciliation and branch-lifecycle read-back — 2026-12-16

**Completed:** [Issue #513](https://github.com/mojtaba-arvin/prefetchguard/issues/513), [PR #514](https://github.com/mojtaba-arvin/prefetchguard/pull/514), merged as `e765f417e931d47e5b128bff85cfb22a99f648dd`.

- Removed only the completed Langflow 1.14.0 qualification bullet from the `Unreleased` section of `CHANGELOG.md`; retained the heading, historical release sections, and synthetic-evidence caution.
- Exact PR head `65b01c6626d587bdcb3ecbaa50081f611b7cfa8b` passed CI run [#49728088785](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49728088785), including the `required` gate, documentation checks, lint, security scan, and exact-change classifier. The CI path-routed product suites were skipped because the only changed file was `CHANGELOG.md`; this is not a product qualification run.
- Branch Naming run [#49728088778](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49728088778) and PR Commit Message Policy run [#49728088765](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49728088765) both succeeded.
- The task branch `docs/issue-513-clean-unreleased-changelog` was the only non-default branch; it was removed automatically after merge. Live read-back confirms only protected `main` remains and there are zero open pull requests.
- Issue #513 is closed as completed. Machine-maintained pending-work index #482 and deferred post-v1 Collector profile #364 remain distinct from active repository-owned OSS delivery work.

This is documentation and inventory reconciliation only. It changes no package version, published artifact, product behavior, deployment qualification, or production-readiness claim.


## Post-merge CI evidence for PR #516 — 2026-12-16

**Completed:** [Issue #517](https://github.com/mojtaba-arvin/prefetchguard/issues/517), [PR #516](https://github.com/mojtaba-arvin/prefetchguard/pull/516), merged to `main` as `dbecba1a78376c6c942fcd59e4f65ca28d02cabc`.

- Post-merge push CI [run #49734861530](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49734861530) completed successfully on the exact merge commit. The `required` gate, documentation checks, lint, security scan, change classifier, Langflow path detection, and Haystack path detection succeeded.
- Product-specific suites, including the Langflow adapter and Docker integration, were correctly skipped because the merge changed only the operational roadmap. This run is not a new Langflow host qualification or product test execution.
- Post-merge read-back confirms the pending-work index has no active issues or open PRs, and the only branch is protected `main`.

This records CI evidence only; it changes no product behavior, package version, artifact, or deployment-readiness claim.
