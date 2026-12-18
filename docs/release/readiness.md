# Release readiness

## Current published release

`release/versions.json` is the canonical package/release metadata declaration.
The current published package release is **1.1.2** (stable; released 2026-12-13).
The versioned decision, policy, provenance, collector, and evidence contracts
remain **1.0.0**.

These are intentionally separate version axes. A stable contract schema can be
consumed by pre-1.0 packages. Do not silently rewrite contract versions when
changing package versions. Update package manifests, npm lockfile roots, and
the canonical release declaration together.

The published [v1.1.2 GitHub Release](https://github.com/mojtaba-arvin/prefetchguard/releases/tag/v1.1.2) is a P0 Python-only release built from exact source commit
`1ddd48d053c2a75e62960a78d68e26b6a67f287c`; protected tag `v1.1.2` resolves to that commit. Publication run
[#49153888375](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49153888375) built and uploaded both P0 wheel/sdist pairs and verified their published
PyPI JSON API file hashes. Its immediate pip clean-install step ran before the PyPI Simple index had propagated 1.1.2. Bounded retry handling was merged
in [PR #396](https://github.com/mojtaba-arvin/prefetchguard/pull/396), and a read-only verifier was added in
[PR #397](https://github.com/mojtaba-arvin/prefetchguard/pull/397). Standalone verification run
[#49155418332](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49155418332) passed clean public-index installation of core, policy, and
`prefetchguard-policy[core]`, asserted both package versions, and passed `pip check`. No P1/P2 package or OCI runtime image is included in v1.1.2.

The Collector OCI image remains available separately in GHCR at immutable digest `sha256:2571c99288c37384e62db571632fc868714a5f3e984e496015dd9e8770db5190`. This is an existing published artifact; v1.1.2 did not republish it. Public anonymous access is now verified: [PR #466](https://github.com/mojtaba-arvin/prefetchguard/pull/466) removed the GHCR login and `packages: read` permission from the installation check, and exact-head CI run [#49361105355](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49361105355) passed `collector-published-image` using an unauthenticated pull of the exact digest, followed by hardened runtime, authentication, readiness, SQLite online-backup, and persistent-volume recreation checks. [Issue #464](https://github.com/mojtaba-arvin/prefetchguard/issues/464) is completed and closed.

The offline bundle, SBOMs, checksums, and Collector image metadata attached to
[v1.1.1](https://github.com/mojtaba-arvin/prefetchguard/releases/tag/v1.1.1) remain historical release assets; v1.1.2 does not claim to republish those artifacts.
The prior releases remain historical records:

- **1.1.1** — stable, released 2026-12-13; superseded by v1.1.2 because the immutable policy artifact lacked the documented `[core]` extra. Its tag and PyPI files remain unchanged.

- **1.1.0** — stable, released 2026-12-13; superseded by v1.1.1 after CI exposed stale package pins in the self-hosted Langflow Dockerfile.
- **1.0.1** — stable, released 2026-12-04.
- **1.0.0** — stable GA, released 2026-12-01.
- **1.0.0-rc.1** — prerelease candidate, released 2026-11-30.

The current metadata is:

| Axis | Current value |
| --- | --- |
| Package/release version | `1.1.2` |
| Contract version | `1.0.0` |
| Release status | `released` |
| License | MIT |

## Python package distribution — ADR-012

**Distribution boundary:** reusable Python libraries are published to PyPI; the Collector and other deployable runtime components remain OCI images on GHCR. PyPI is not the Collector deployment channel.

**Current PyPI status: `FULLY VERIFIED` for P0 version `1.1.2` (2026-12-13).** Both P0 projects have public `1.1.2` wheel and sdist artifacts. The publication workflow verified the exact uploaded file hashes through PyPI JSON read-back. The standalone public-index verifier [#49155418332](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49155418332) installed `prefetchguard-core==1.1.2`, `prefetchguard-policy==1.1.2`, and `prefetchguard-policy[core]==1.1.2` in clean environments, asserted both import versions, and passed `pip check`. The immutable `1.1.1` files remain unchanged. Follow-up #391 is complete.

### P0 package publication — v1.1.2

Only these two distributions are included in the P0 PyPI release:
- `prefetchguard-core` — dependency-free framework-neutral SDK.
- `prefetchguard-policy` — deterministic policy evaluator; PyYAML and jsonschema are runtime dependencies. The optional `[core]` extra installs the matching `prefetchguard-core` package for callers using `evaluate_policy_core`.

The following public-index commands were verified in isolated environments by run [#49155418332](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49155418332):

```sh
python -m pip install "prefetchguard-core==1.1.2"
python -m pip install "prefetchguard-policy==1.1.2"
python -m pip install "prefetchguard-policy[core]==1.1.2"
```

The first publish run [#49153888375](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49153888375) uploaded both packages and verified their exact published hashes, but its immediate pip install ran before the PyPI Simple index propagated the version. PR #396 added bounded propagation retries. A subsequent publisher retry [#49154739940](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49154739940) failed closed because a fresh build did not reproduce the already-published artifact hashes; it performed no upload and overwrote nothing. PR #397 added a separate read-only verifier so published artifacts can be tested without rebuilding or republishing them.

`publish-python.yml` remains bound to the exact release tag and workflow SHA. It never overwrites an existing PyPI version: a retry may be a no-op only when both expected artifact filenames and SHA-256 hashes exactly match.

### Current publication controls and remaining owner gates

The two PyPI Trusted Publisher mappings have been confirmed for owner `mojtaba-arvin`, repository `prefetchguard`, and workflow `publish-python.yml`:

| PyPI project | OIDC Environment |
| --- | --- |
| `prefetchguard-core` | `pypi` |
| `prefetchguard-policy` | `pypi-policy` |

Both publication jobs passed their runtime custom deployment-policy checks in run [#49135355618](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49135355618), and both upload steps completed successfully. The overall run remained failed because its post-upload verification did not pass.

The independent `release-approval` Environment and dedicated single-repository Release App are **not required** under the revised, merged release contract (PRs [#384](https://github.com/mojtaba-arvin/prefetchguard/pull/384) and [#386](https://github.com/mojtaba-arvin/prefetchguard/pull/386)). Do not recreate these prerequisites. Keep the two per-project OIDC Environments separate and retain their protected `main`/`v*` deployment policies.

Gateway instance requalification [#5244](https://github.com/mojtaba-arvin/github-agent-gateway/issues/5244) verified this public target, Gateway pin `c12ccf84905e40ab645cc883d153374b1e21260f`, App installation `189590100`, and grants `actions:write`, `administration:write`, `contents:write`, and `metadata:read`. GH-007 created tag `v1.1.2`, GH-008 created/published its GitHub Release, and GH-001 dispatched the standalone verifier; each operation was read back through Gateway.

Fresh GH-013 inventory [#5209](https://github.com/mojtaba-arvin/github-agent-gateway/issues/5209) and ruleset read-back [#5211](https://github.com/mojtaba-arvin/github-agent-gateway/issues/5211) verified active repository ruleset `protect-version-tags` (ID `29419317`): target `tag`, include `refs/tags/v*`, active enforcement, `update` and `deletion` rules, and `current_user_can_bypass: never`. Version-tag protection is **SATISFIED**; do not create a duplicate or add bypass actors. The default-branch ruleset was not changed.

GH-005 branch/ref deletion permission map is now qualified by Gateway GH-022 [#6061](https://github.com/mojtaba-arvin/github-agent-gateway/issues/6061). The attestation verifies target repository ID `1477360575`, Gateway ref `c12ccf84905e40ab645cc883d153374b1e21260f`, skill `0.1.0-rc.2`, App `6081322` / installation `189590100`, and exact grants: `actions:read`, `administration:read`, `contents:write`, `issues:read`, `metadata:read`, and `pull_requests:read`. This satisfies GH-005's required permission map. GH-005 successfully deleted the superseded `feat/hf-dataset-infrastructure-engineering` ref at SHA `668244df9f896f8199d5bcef3f31d5551c666a9a` through queue run [#49317901761](https://github.com/mojtaba-arvin/github-agent-gateway/actions/runs/49317901761) (issue [#6076](https://github.com/mojtaba-arvin/github-agent-gateway/issues/6076)), using per-ref and default-branch SHA preconditions. The complete current branch inventory contains only protected `main`; no other obsolete refs remain in this repository. Any future branch deletion must use GH-005 with an exact per-ref expected SHA and race-window acknowledgement; no direct deletion, ruleset bypass, or central App permission broadening is used.

The exact installation was requalified against the current Gateway pin on 2026-12-15: GH-022 [#6506](https://github.com/mojtaba-arvin/github-agent-gateway/issues/6506) returned `GATEWAY_INSTANCE_QUALIFIED` for Gateway `72b81a9ec8310aa73dbd326dd56f411b64bac384`, skill `0.1.0-rc.5`, and the same required permission set. A subsequent GH-005 operation [#6536](https://github.com/mojtaba-arvin/github-agent-gateway/issues/6536) / queue run [#49506706817](https://github.com/mojtaba-arvin/github-agent-gateway/actions/runs/49506706817) deleted the superseded Langflow documentation branch at its exact expected SHA and confirmed the changed path was preserved with no unique content discarded. The target read-back confirmed only `main` remains. The per-ref non-atomic deletion race-window acknowledgement remains mandatory for each future deletion.

The original upload and read-only verification evidence is:

- [#49135355618](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49135355618): build passed; both P0 upload steps passed; post-upload verification failed.
- [#49138508236](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49138508236): exact source-run qualification and PyPI artifact hashes passed; both base-package clean installs passed; the `[core]` extra check failed because PyPI 1.1.1 does not advertise that extra.
- [#49136300978](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49136300978): retry stopped at the existing-version/hash guard before either upload; no artifact was overwritten.

Follow-up [#391](https://github.com/mojtaba-arvin/prefetchguard/issues/391) completed with v1.1.2. Preserve the existing `1.1.1` tag, GitHub Release, and PyPI files unchanged. The v1.1.2 P0 publication is fully verified by exact PyPI file-hash read-back and clean public-index installation of core, policy, and policy `[core]` extra. P1/P2 qualification is complete; their separate protected publication workflow and PyPI Trusted Publisher mappings are tracked under Issue #532.

PyPI project settings can be rechecked at [core publishing settings](https://pypi.org/manage/project/prefetchguard-core/settings/publishing/) and [policy publishing settings](https://pypi.org/manage/project/prefetchguard-policy/settings/publishing/). Do not create or store a PyPI API token.

### P1/P2 Python distribution qualification — complete; publication pending

Tracking: [Issue #532](https://github.com/mojtaba-arvin/prefetchguard/issues/532). PR [#534](https://github.com/mojtaba-arvin/prefetchguard/pull/534) merged the exact-head qualification path. Exact source SHA `7f6c13d88757018f1898f76d4edb780abf67b572` passed [CI run #50244028644](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/50244028644): all eight distributions produced one wheel and one sdist, Twine metadata checks passed, fresh virtual-environment installs and package unit suites passed, LangChain and OpenTelemetry extras were exercised separately, the audit CLI smoke test passed, and every environment passed `pip check`. The Langflow host integration also passed against the pinned Langflow 1.14.0 Docker/API acceptance workflow in the same run. The artifact manifest records 20 files including the P0 companion distributions used for isolated adapter tests.

- **P1:** `prefetchguard-provenance`, `prefetchguard-privacy`, `prefetchguard-langchain`, `prefetchguard-otel`.
- **P2:** `prefetchguard-metrics`, `prefetchguard-audit`, `prefetchguard-alerts`, `prefetchguard-langflow`.

The protected OIDC publication workflow was merged in [PR #539](https://github.com/mojtaba-arvin/prefetchguard/pull/539) at main SHA `39ac44db6547c6ed69d8ba2109b7157ea7d630cf`. Exact-head CI [#50272676938](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/50272676938) passed all eight P1/P2 builds, package tests, clean artifact installs, and Langflow 1.14.0 Docker/API acceptance. These packages are **not yet claimed as published**. Publication remains gated on: (1) registering `.github/workflows/publish-optional-python.yml` in the externally managed GH-001 routing document ([Gateway issue #8721](https://github.com/mojtaba-arvin/github-agent-gateway/issues/8721)); (2) verifying all eight per-project PyPI Trusted Publisher mappings for Environment `pypi`; and (3) successful exact PyPI JSON hash read-back plus clean public-index installation. Existing P0 v1.1.2 artifacts remain unchanged.

## Validation commands

Run:

```sh
python scripts/release/verify_metadata.py
cd scripts/release && python -m unittest -v
python -m unittest discover -s tests/release -p 'test_*.py' -v
```

The validator checks every discovered Python package manifest, TypeScript
package manifest and npm lockfile root, a curated set of canonical
schema/runtime/integration/documentation contract-version sentinels, the
declared MIT license, the repository license file, and all four pinned
PrefetchGuard package versions in `deploy/langflow/Dockerfile`. It is a
consistency check, not a release approval or artifact attestation.

## Requirements for a future release

A future package release requires an explicit version/status/changelog update
and a new exact-tag run. In particular:

- Review schema compatibility and deprecation policy independently from package
  SemVer.
- Prepare release notes from merged changes; do not claim unsupported
  compatibility, security, performance, or compliance guarantees.
- Build wheels and npm tarballs from the exact tag commit in a clean environment.
- Publish SHA-256 checksums and SBOMs for the actual release artifacts.
- Retain successful workflow run IDs and artifact digests with the release.
- Verify clean-environment install/smoke tests and offline bundle checks.
- Require the pinned Langflow Docker/API acceptance to build the self-hosted
  image from local wheels and execute the authenticated synthetic Flow API.
  The same acceptance script is run by PR CI and Verified Release.
- For a prebuilt Collector image, verify the published image digest, exact source
  revision, SBOM/provenance metadata, and package access before documenting the
  image as deployable. Do not infer these properties from a tag name or a
  successful source build alone.

For subsequent tags, the Verified Release workflow now also re-runs the pinned
Langflow Docker/API acceptance before publication, alongside package tests,
cross-language synthetic acceptance, security/dependency/license audits, and
network-isolated offline installation. It publishes the verified offline archive, artifact manifest,
a CycloneDX inventory SBOM containing the exact staged artifact hashes, Python
and npm dependency SBOMs, license inventory, and SHA-256 checksums. The
distribution inventory SBOM and dependency-graph SBOMs are separate artifacts
with explicit scopes; neither is represented as a publisher signature or
cryptographic attestation.

## Evidence boundary

CI synthetic bundles, fixture-derived metrics, and local evaluator benchmarks
remain explicitly synthetic/local evidence. A published package or image does
not qualify an independently operated deployment, establish a production SLA,
or prove production RAG/MCP performance.

The external RAG/MCP pilot is not an active workstream or OSS release gate. The dated [2026-12-12 admission report](../operations/external-pilot-status-2026-12-12.md) is archived as historical evidence only. No independent pilot is planned or required for repository-owned implementation, testing, documentation, packaging, or release. The former issue chain (#109, #130, #131, #134–#141, and #193) is historical, not an active OSS delivery dependency. Any separately requested third-party environment access remains outside this project scope and requires authorization from that environment's owner.
Likewise, deployment-owner qualification for Collector filesystem recovery, capacity/soak, and PostgreSQL HA remains separate from repository-owned CI and release evidence.


## Current Gateway qualification — 2026-12-16

The historical GH-022 pins and attestations above are retained as audit history; they are not the current consumer pin. The target's live `.github/agent-gateway.json` and `.github/agent-gateway-skill.json` agree on immutable Gateway source `02f80f6c40089e7689b4e470c49b1b3289a13084`. At that exact commit, the canonical `skills/github-agent-gateway/SKILL.md` and `VERSION` were read back; `VERSION` is `0.1.0-dev.24`, matching the target lock. The 2026-12-16 operational roadmap records GH-022 qualification #6834 and the exact GH-005 permission qualification #6841 for target repository ID `1477360575`, App `6081322` / installation `189590100`, including `contents:write`, `administration:read`, `pull_requests:read`, `issues:read`, and `actions:read`. The roadmap also records the subsequent branch lifecycle operations #6845 and #6867, including the oversized-compare repair path and expected-SHA/read-after-delete evidence.

This qualification describes the installed Gateway source and permission evidence only. It is not blanket authorization for any future privileged operation: each request still requires its exact registered capability, target eligibility, request/result correlation, per-operation expected-SHA checks where applicable, explicit race-window acknowledgement for ref deletion, terminal Gateway evidence, and independent target read-back. No permissions, repository protections, tags, releases, or product behavior are changed by this documentation update.
