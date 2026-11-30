# Release readiness

## Version axes

release/versions.json is the canonical package/release metadata declaration.
The repository currently has two intentionally separate version axes:

- Distributable Python and npm packages: **1.0.0-rc.1** (release candidate).
- Versioned decision, policy, provenance, collector, and evidence contracts:
  **1.0.0**.

A stable contract schema can be consumed by pre-1.0 packages. Do not silently
rewrite contract versions when changing package versions. Update package
manifests, npm lockfile roots, and this release declaration together.

Run:

    python scripts/release/verify_metadata.py
    cd scripts/release && python -m unittest -v

The validator checks every discovered Python package manifest, TypeScript package
manifest and npm lockfile root, a curated set of canonical schema/runtime/
integration/documentation contract-version sentinels, the declared MIT license,
and the repository license file. It is a consistency check, not a release approval or artifact
attestation.

## v1.0 release candidate

Issues #6-#32 and governance issue #34 are closed. The current canonical
package version is **1.0.0-rc.1**, and the tag workflow publishes it only as a
GitHub prerelease. It is not a stable v1.0.0 GA release. A final release needs
a separate explicit version/status/changelog update and a new exact-tag run.

The v1.0.0-rc.1 tag workflow performs the candidate build and all checks from
the exact tag commit. A future stable release must repeat the same process after
a separate explicit version/status/changelog update. In particular:

- Review schema compatibility and deprecation policy independently from package
  SemVer.
- Prepare release notes from merged changes; do not claim unsupported
  compatibility, security, performance, or compliance guarantees.
- Build wheels and npm tarballs from the exact tag commit in a clean environment.
- Publish SHA-256 checksums and SBOMs for the actual release artifacts.
- Retain successful workflow run IDs and artifact digests with the release.
- Verify clean-environment install/smoke tests and offline bundle checks.

The tagged release workflow re-runs package tests, cross-language synthetic
acceptance, security/dependency/license audits, and network-isolated offline
installation. It publishes the verified offline archive, artifact manifest,
a CycloneDX inventory SBOM containing the exact staged artifact hashes, Python
and npm dependency SBOMs, license inventory, and SHA-256 checksums. The
distribution inventory SBOM and dependency-graph SBOMs are separate artifacts
with explicit scopes; neither is represented as a publisher signature or
cryptographic attestation.

## Evidence boundary

CI synthetic bundles, fixture-derived metrics, and local evaluator benchmarks
remain explicitly synthetic/local evidence. A real external RAG/MCP pilot is
tracked separately in post-v1 issue #109 and is not a v1 release blocker.
