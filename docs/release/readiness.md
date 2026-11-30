# Release readiness

## Version axes

release/versions.json is the canonical package/release metadata declaration.
The repository currently has two intentionally separate version axes:

- Distributable Python and npm packages: **0.1.0** (pre-1.0).
- Versioned decision, policy, provenance, collector, and evidence contracts:
  **1.0.0**.

A stable contract schema can be consumed by pre-1.0 packages. Do not silently
rewrite contract versions when changing package versions. Update package
manifests, npm lockfile roots, and this release declaration together.

Run:

    python scripts/release/verify_metadata.py
    cd scripts/release && python -m unittest -v

The validator checks every discovered Python package manifest, TypeScript package
manifest and npm lockfile root, the declared MIT license, and the repository
license file. It is a consistency check, not a release approval or artifact
attestation.

## v1.0 release gate

Do not publish or tag v1.0.0 until all product issues #6-#32 and governance issue
#34 are merged, the exact-main acceptance/security/evidence/offline workflows
pass, and the release candidate is tested from clean environments.

Before tagging:

- Set all distributable packages to the approved release version and update
  their lockfiles in one reviewed change.
- Review schema compatibility and deprecation policy independently from package
  SemVer.
- Prepare release notes from merged changes and the changelog; do not claim
  unsupported compatibility, security, performance, or compliance guarantees.
- Build wheels and npm tarballs from the exact tag commit in a clean environment.
- Publish SHA-256 checksums and an SBOM for the actual release artifacts.
- Retain the successful workflow run IDs and artifact digests with the release.
- Verify clean-environment install/smoke tests and offline bundle checks.

The offline deployment bundle is not by itself a signed release or complete
SBOM. Dependency-audit CI artifacts must not be described as a release SBOM
unless they enumerate the exact published artifacts and dependencies.

## Evidence boundary

CI synthetic bundles, fixture-derived metrics, and local evaluator benchmarks
remain explicitly synthetic/local evidence. A real external RAG/MCP pilot is
tracked separately in post-v1 issue #109 and is not a v1 release blocker.
