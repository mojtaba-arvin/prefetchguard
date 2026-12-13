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

**Current PyPI status:** `NOT PUBLISHED / NOT VERIFIED`. The current GitHub release and package metadata version is `1.1.1`; this does not imply that any package is present on PyPI.

### Initial P0 publication

Only these two distributions are in the first PyPI release:
- `prefetchguard-core` — dependency-free framework-neutral SDK.
- `prefetchguard-policy` — deterministic policy evaluator; PyYAML and jsonschema are runtime dependencies. The optional `[core]` extra installs `prefetchguard-core` for callers using `evaluate_policy_core`.

Install commands after PyPI publication is independently verified:

```sh
python -m pip install prefetchguard-core
python -m pip install prefetchguard-policy
python -m pip install "prefetchguard-policy[core]"
```

The `Publish Python distributions` workflow supports the initial `v1.1.1` publication from protected `main` only as a packaging-only repack: it verifies the existing published GitHub release, requires both P0 package source trees to be unchanged since the release tag, and builds from the exact current main SHA. The resulting PyPI attestations identify that actual source SHA. Future releases publish from their matching, already-published version tags. Existing PyPI versions are never overwritten; a retry is a no-op only after both expected artifact filenames and SHA-256 hashes match exactly.

### Owner-controlled publication setup

Before dispatching the initial workflow, verify both PyPI project names are available and configure a Trusted Publisher for each project (or a pending publisher for a not-yet-created project) with:

| Setting | Value |
| --- | --- |
| PyPI project | `prefetchguard-core` and `prefetchguard-policy` |
| Publisher | GitHub Actions |
| Owner | `mojtaba-arvin` |
| Repository | `prefetchguard` |
| Workflow filename | `publish-python.yml` |
| Environment | `pypi` |

Dispatch eligibility is currently **BLOCKED**. The existing central Gateway App qualification (#4893) does not include `actions:write` or `administration:write`, so GH-001 workflow dispatch and GH-014 ruleset mutation are not authorized. The repository policy requires a dedicated single-repository Release App; its installation and exact permission scope are not verified. Do not broaden the central all-repository App or substitute a raw REST dispatch. Once the release identity and Gateway route are explicitly qualified, dispatch through GH-001 using workflow path `.github/workflows/publish-python.yml`, ref `main`, input `release_tag=v1.1.1`, and `request_id_input=gateway_request_id`; correlate the exact target run and read its terminal result. Read-only GH-013 inventory completed in Gateway issue #4952. It found only the active `default-branch-protection` ruleset (ID `28369706`, target `branch`); no version-tag ruleset exists. The `v*` tag-protection prerequisite is therefore **NOT SATISFIED**. GH-014 ruleset mutation requires `administration:write`, which the central Gateway App does not have; do not broaden that all-repository App. Create a separate `release-approval` Environment with required reviewers and custom deployment policies for protected `main` and protected version tags matching `v*`. Create the OIDC-bound `pypi` Environment separately, with its own `main`/`v*` deployment policies. The workflow checks both configurations, refuses to publish from an unprotected ref, and binds build, human approval, and publication to the exact workflow SHA captured at dispatch. The repository's release policy also requires a dedicated single-repository Release App installed only on `prefetchguard`; its owner-controlled setup and exact permission scope are still `NOT VERIFIED` and must not be inferred from the central Gateway App. Existing Gateway qualification evidence for the central App (#4893) shows `administration:read`, `contents:write`, and `pull_requests:read`, but not `actions:write` or `administration:write`; therefore GH-001 workflow dispatch and GH-014 ruleset mutation are not currently authorized. Do not broaden the central all-repository App to bypass this release boundary. The workflow independently checks these protections before requesting an OIDC token. Do not create or store a PyPI API token.

For existing projects, configure publishers from [PyPI project publishing settings](https://pypi.org/manage/project/prefetchguard-core/settings/publishing/) and [policy publishing settings](https://pypi.org/manage/project/prefetchguard-policy/settings/publishing/). For new projects, use [PyPI account-level pending publisher settings](https://pypi.org/manage/account/publishing/). A project-name lookup and publisher setup are owner-controlled; no publication is claimed until PyPI read-back confirms it.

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
