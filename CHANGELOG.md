# Changelog

All notable changes to PrefetchGuard are documented here.

This project follows Semantic Versioning for distributable packages. The decision,
policy, provenance, collector, and evaluation schemas have their own contract
version and are not implicitly coupled to the package release version.

## 1.0.0-rc.1 — Release Candidate (2026-11-30)

- Publish the first versioned PrefetchGuard OSS release candidate after the v1
  implementation, governance, integration, evidence, and security gates closed.
- Align all Python and npm packages, runtime version constants, dashboard
  metadata, provenance agent defaults, and npm lockfile roots at
  **1.0.0-rc.1**; retain the independent decision/policy/provenance/evidence
  contract version **1.0.0**.
- Include the verified offline distribution, artifact manifest, CycloneDX
  distribution inventory SBOM, Python/npm dependency SBOMs, license inventory,
  and SHA-256 checksums in the tagged prerelease.
- Re-run unit, contract, synthetic cross-language integration, performance,
  comparative evaluation, dependency/security, and network-isolated offline
  installation checks from the exact tag commit.
- This is a prerelease candidate, not a stable GA release. Synthetic fixtures
  and local benchmark results are not evidence of production RAG/MCP
  performance; the external pilot remains tracked in post-v1 issue #109.

## Unreleased

- Complete the OSS v1 release notes only after issue #33 has verified the exact
  tagged commit, package artifacts, checksums, SBOM, and all blocking
  acceptance/security/offline/evidence workflows.
- Do not interpret synthetic fixtures or local evaluator timings as production
  retrieval or deployment performance.
