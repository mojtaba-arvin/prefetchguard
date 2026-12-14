# Changelog

All notable changes to PrefetchGuard are documented here.

This project follows Semantic Versioning for distributable packages. The decision,
policy, provenance, collector, and evaluation schemas have their own contract
version and are not implicitly coupled to the package release version.

## 1.1.2 — P0 optional core extra alignment (2026-12-13)

- Publish the P0 core and policy distributions from one immutable source revision with the policy `[core]` extra requiring the matching core package version.
- Extend release metadata validation to reject a missing or version-mismatched policy `[core]` dependency.

## 1.1.1 — Self-hosted Langflow release alignment (2026-12-13)

- Align the self-hosted Langflow image's four local PrefetchGuard package pins with the canonical package release version.
- Extend release metadata validation and unit tests to reject future drift between the canonical package version and the Langflow Dockerfile.

## 1.1.0 — Governed Langflow integration (2026-12-13)

- Add the optional Python Langflow adapter with a trusted server-installed PrefetchGuard retriever component; keep the framework-neutral SDK and other adapters independently usable.
- Add pinned Langflow 1.13.2 Docker/API synthetic acceptance and a reproducible self-hosted Langflow image built from local PrefetchGuard wheels with hardened server configuration.
- Preserve the guarded execution contract: allowed retrieval invokes the wrapped retriever once; denied, deferred, malformed, or evaluator-failure paths do not invoke it.
- Preserve the local-first Collector restore lifecycle by retaining the prior running/stopped state and failing closed when the state cannot be determined.

## 1.0.1 — Operational lifecycle update (2026-12-04)

- Add a guarded single-node SQLite restore workflow with verified input, a retained pre-restore snapshot, staged publication, rollback handling, and operator documentation.
- Add deployment-configurable per-process ASGI admission limits with bounded startup validation and explicit overload behavior.
- Require immutable Collector OCI digests, exact source-revision linkage, and SBOM/provenance verification before documenting a published image as deployable; the existing v1.0.0 image remains unverified.

## 1.0.0 — Stable Release (2026-12-01)

- Promote the previously published 1.0.0-rc.1 candidate to the stable 1.0.0 package version after the dedicated stable release workflow revalidates the complete release gate.
- Align Python and npm package manifests, lockfile roots, runtime version constants, dashboard metadata, and the provenance policy-agent version at 1.0.0.
- Keep the decision, policy, provenance, and evidence contract versions independently pinned at 1.0.0.
- The external RAG/MCP pilot remains separate; this stable release does not claim independent production deployment or production retrieval performance.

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

- Qualify the pinned Langflow 1.14.0 self-hosted image and authenticated synthetic Docker/API path, limited to the exact digest and synthetic flow (PR #450).
- Do not interpret synthetic fixtures or local evaluator timings as production
  retrieval or deployment performance.
