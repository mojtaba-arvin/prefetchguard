# Release readiness

## Current published release

`release/versions.json` is the canonical package/release metadata declaration.
The current published package release is **1.1.1** (stable; released 2026-12-13).
The versioned decision, policy, provenance, collector, and evidence contracts
remain **1.0.0**.

These are intentionally separate version axes. A stable contract schema can be
consumed by pre-1.0 packages. Do not silently rewrite contract versions when
changing package versions. Update package manifests, npm lockfile roots, and
the canonical release declaration together.

The published [v1.1.1 GitHub Release](https://github.com/mojtaba-arvin/prefetchguard/releases/tag/v1.1.1)
is built from source commit
`18b30453db9d6bb0c7b743613ced5f50b32a80d7`. The [Verified Release workflow](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49063866734)
completed successfully on that exact SHA. The exact-head [CI workflow](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49063870505)
also passed, including the pinned Langflow Docker image build and authenticated
synthetic Flow API acceptance.

The release assets include the offline distribution bundle, artifact manifest,
distribution and dependency SBOMs, license inventory, SHA-256 checksums, and
Collector image metadata. The published Collector image is
`ghcr.io/mojtaba-arvin/prefetchguard/collector@sha256:66f6d1044e7f036bec5b67c57d282bcc6ffd10f54466ae354e740a3e9db7972f`.
Its [collector-image.json record](https://github.com/mojtaba-arvin/prefetchguard/releases/download/v1.1.1/collector-image.json)
is attached to the same release. Verify the digest and source-revision linkage
before using or advertising a prebuilt image.

The prior releases remain historical records:

- **1.1.0** — stable, released 2026-12-13; superseded by v1.1.1 after CI exposed stale package pins in the self-hosted Langflow Dockerfile.
- **1.0.1** — stable, released 2026-12-04.
- **1.0.0** — stable GA, released 2026-12-01.
- **1.0.0-rc.1** — prerelease candidate, released 2026-11-30.

The current metadata is:

| Axis | Current value |
| --- | --- |
| Package/release version | `1.1.1` |
| Contract version | `1.0.0` |
| Release status | `released` |
| License | MIT |

## Python package distribution — ADR-012

**Distribution boundary:** reusable Python libraries are published to PyPI; the Collector and other deployable runtime components remain OCI images on GHCR. PyPI is not the Collector deployment channel.

**Current PyPI status: `PARTIALLY PUBLISHED / NOT FULLY VERIFIED` (2026-12-13).** Both P0 projects have `1.1.1` files on PyPI. The original upload run completed both upload steps, and the original-artifact verifier matched the published wheel/sdist hashes and passed clean installation/import of both base packages. The documented `prefetchguard-policy[core]` extra is **not available** in the published `1.1.1` metadata because the immutable `v1.1.1` source tag predates that extra. See the exact evidence and follow-up in [#377](https://github.com/mojtaba-arvin/prefetchguard/issues/377) and [#391](https://github.com/mojtaba-arvin/prefetchguard/issues/391). Do not overwrite or recreate `1.1.1`.

### Initial P0 publication

Only these two distributions are in the first PyPI release:
- `prefetchguard-core` — dependency-free framework-neutral SDK.
- `prefetchguard-policy` — deterministic policy evaluator; PyYAML and jsonschema are runtime dependencies. The optional `[core]` extra installs `prefetchguard-core` for callers using `evaluate_policy_core`.

Base installation of both `1.1.1` packages is verified. The optional-extra command remains unsupported for `1.1.1`; use it only after follow-up #391 is released and verified:

```sh
python -m pip install prefetchguard-core
python -m pip install prefetchguard-policy
python -m pip install "prefetchguard-policy[core]"
```

The `Publish Python distributions` workflow checks out and builds from the exact existing release tag, while separately binding the workflow implementation to the exact dispatch SHA. The `v1.1.1` tag's policy manifest does not declare the `[core]` extra even though current `main` does; the published artifact therefore cannot satisfy that extra without changing an immutable version. The next release must use a new, unused patch version and its exact tag (tracked by #391). Existing PyPI versions are never overwritten; a retry is a no-op only after both expected artifact filenames and SHA-256 hashes match exactly.

### Current publication controls and remaining owner gates

The two PyPI Trusted Publisher mappings have been confirmed for owner `mojtaba-arvin`, repository `prefetchguard`, and workflow `publish-python.yml`:

| PyPI project | OIDC Environment |
| --- | --- |
| `prefetchguard-core` | `pypi` |
| `prefetchguard-policy` | `pypi-policy` |

Both publication jobs passed their runtime custom deployment-policy checks in run [#49135355618](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49135355618), and both upload steps completed successfully. The overall run remained failed because its post-upload verification did not pass.

The independent `release-approval` Environment and dedicated single-repository Release App are **not required** under the revised, merged release contract (PRs [#384](https://github.com/mojtaba-arvin/prefetchguard/pull/384) and [#386](https://github.com/mojtaba-arvin/prefetchguard/pull/386)). Do not recreate these prerequisites. Keep the two per-project OIDC Environments separate and retain their protected `main`/`v*` deployment policies.

Gateway instance qualification [#5100](https://github.com/mojtaba-arvin/github-agent-gateway/issues/5100) completed for this exact public target. It verified repository ID `1477360575`, Gateway pin `c12ccf84905e40ab645cc883d153374b1e21260f`, App installation `189590100`, and grants `actions:write`, `administration:write`, `contents:read`, and `metadata:read`. Therefore GH-001 workflow dispatch and GH-014 repository-ruleset mutation are permission-qualified for this installation; use the exact registered Gateway operations and read back their results.

Fresh GH-013 inventory [#5209](https://github.com/mojtaba-arvin/github-agent-gateway/issues/5209) and ruleset read-back [#5211](https://github.com/mojtaba-arvin/github-agent-gateway/issues/5211) verified active repository ruleset `protect-version-tags` (ID `29419317`): target `tag`, include `refs/tags/v*`, active enforcement, `update` and `deletion` rules, and `current_user_can_bypass: never`. Version-tag protection is **SATISFIED**; do not create a duplicate or add bypass actors. The default-branch ruleset was not changed.

The remaining permission boundary is Contents:write. The qualified installation grants only `contents:read`; GH-005 branch/ref deletion and GH-007 version-tag creation / GH-008 release creation require `contents:write`. GH-005 also requires `pull_requests:read`, `issues:read`, and `actions:read`; the current `actions:write` and `administration:write` grants satisfy the latter read levels, but `contents:write`, `pull_requests:read`, and `issues:read` are absent. These operations remain unavailable through this installation. Do not broaden the central all-repository App or bypass Gateway with raw REST/CLI. This blocks deletion of obsolete refs and creation of a new release tag/GitHub Release until an explicitly authorized contents-write route is configured.

The original upload and read-only verification evidence is:

- [#49135355618](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49135355618): build passed; both P0 upload steps passed; post-upload verification failed.
- [#49138508236](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49138508236): exact source-run qualification and PyPI artifact hashes passed; both base-package clean installs passed; the `[core]` extra check failed because PyPI 1.1.1 does not advertise that extra.
- [#49136300978](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49136300978): retry stopped at the existing-version/hash guard before either upload; no artifact was overwritten.

Follow-up [#391](https://github.com/mojtaba-arvin/prefetchguard/issues/391) tracks the next unused patch version and complete optional-extra metadata. Preserve the existing `1.1.1` tag, GitHub Release, and PyPI files unchanged. Do not claim the PyPI release fully verified until the new version's exact files, provenance, metadata, base installs, and `[core]` extra all pass public-index read-back.

PyPI project settings can be rechecked at [core publishing settings](https://pypi.org/manage/project/prefetchguard-core/settings/publishing/) and [policy publishing settings](https://pypi.org/manage/project/prefetchguard-policy/settings/publishing/). Do not create or store a PyPI API token.

### Deferred Python distributions

- **P1:** `prefetchguard-provenance`, `prefetchguard-privacy`, `prefetchguard-langchain`, `prefetchguard-otel`.
- **P2:** `prefetchguard-metrics`, `prefetchguard-audit`, `prefetchguard-alerts`, `prefetchguard-langflow`.

These remain unpublished until separate artifact, dependency, compatibility, and clean-install qualification is complete. Do not infer PyPI readiness from the presence of a `pyproject.toml`.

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

The external RAG/MCP pilot is tracked separately in post-v1 issue
[#109](https://github.com/mojtaba-arvin/prefetchguard/issues/109). The latest
[admission assessment](../operations/external-pilot-status-2026-12-12.md)
remains NOT ADMITTED: no independent operator opt-in or external environment
qualification is claimed. Its consent and admission gates remain independent
of OSS package release status.
Likewise, deployment-owner qualification for Collector filesystem recovery,
capacity/soak, and PostgreSQL HA remains separate from repository-owned CI and
release evidence.
