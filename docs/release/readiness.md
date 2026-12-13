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

## Validation commands

Run:

```sh
python scripts/release/verify_metadata.py
cd scripts/release && python -m unittest -v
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
