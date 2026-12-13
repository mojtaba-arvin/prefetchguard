# ADR-012: Publish Python libraries through PyPI and runtime images through GHCR

- **Status:** Accepted; release authorization and source-binding superseded in part by ADR-013
- **Date:** 2026-12-13
- **Decision owner:** Repository owner
- **Related issue:** [#377](https://github.com/mojtaba-arvin/prefetchguard/issues/377)
- **Supersedes:** None

> The PyPI/GHCR distribution boundary and P0/P1/P2 package tiers remain current. ADR-013 supersedes only the release-source and release-authorization model recorded below.

## Context

PrefetchGuard is a monorepo containing reusable Python libraries, optional framework adapters, and deployable runtime components. The Collector already has a verified OCI release path through GHCR. The Python projects have PEP 621 manifests, but the verified release workflow does not provide a complete PyPI publication path, and the ten distributions have different dependency and compatibility profiles.

A single distribution channel would conflate importable libraries with a deployable service. Publishing all ten packages at once would also treat unqualified adapter and operator packages as if they had the same maturity and installation contract as the framework-neutral SDK.

## Decision

### Distribution boundaries

1. **PyPI is the distribution channel for reusable Python libraries and framework adapters.** Each published distribution provides a wheel and source distribution with accurate metadata, README, license notice, supported Python range, dependency declarations, and project URLs.
2. **GHCR remains the distribution channel for the Collector and other deployable OCI runtime components.** The Collector is not a PyPI package, and installing Python SDKs is not a prerequisite for deploying its container.
3. **The core SDK remains framework-neutral and dependency-free.** Optional integrations must not become mandatory core dependencies.
4. **The policy evaluator remains separately installable.** Its adapter to the core types is optional through the `[core]` extra; normal policy parsing/evaluation does not require the core package.

### Staged package adoption

| Stage | Distributions | Entry criteria |
| --- | --- | --- |
| P0 | `prefetchguard-core`, `prefetchguard-policy` | Valid PEP 621 metadata, wheel + sdist builds, isolated installation/import tests, existing package tests, and protected Trusted Publishing |
| P1 | `prefetchguard-provenance`, `prefetchguard-privacy`, `prefetchguard-langchain`, `prefetchguard-otel` | Independent dependency graph, optional import behavior, package data and compatibility matrix verified |
| P2 | `prefetchguard-metrics`, `prefetchguard-audit`, `prefetchguard-alerts`, `prefetchguard-langflow` | CLI/package-data validation, external dependency bounds, and pinned host/framework compatibility verified |

Only P0 is authorized by this decision for the initial publication. P1/P2 remain unpublished until separately qualified; their inclusion in a release manifest does not authorize publishing them.

### Release and publication security

> **Historical record:** the controls in this section describe ADR-012's original accepted model. The release-source and release-authorization requirements were superseded in part by [ADR-013](adr-013-pypi-release-authorization.md); consult ADR-013 for the current model.


- Require a dedicated single-repository Release App for release authorization under the repository's existing capability policy. Its installation and permission scope are owner-controlled; the central Gateway App is not a substitute and must not be broadened implicitly.
- Use GitHub Actions OIDC Trusted Publishing; do not create or store long-lived PyPI API tokens.
- Build and verify artifacts before a separate publish job. The build job has read-only repository permission. Only the publish job receives `id-token: write`.
- Publish only from a version-matched, already-existing GitHub release tag, or for the initial `1.1.1` publication, from protected `main` after verifying that the P0 package source trees are unchanged since the existing `v1.1.1` release tag.
- A separate `release-approval` GitHub Environment must have required-reviewer protection and custom deployment policies for protected `main` and version tags matching `v*`. The OIDC-bound `pypi` Environment has its own custom `main`/`v*` deployment policies and is kept separate from human approval. The workflow checks both configurations and requires GitHub's `github.ref_protected` context to be true for the source branch or tag.
- Initial dispatch and subsequent manual release dispatch use the configured Gateway GH-001 workflow-dispatch capability, with the required `gateway_request_id` input for request/run correlation; independently verify the terminal target run. The normal published-release event remains tag-bound.
- Each PyPI Trusted Publisher must be bound to owner `mojtaba-arvin`, repository `prefetchguard`, workflow `publish-python.yml`, and environment `pypi`.
- Never overwrite an existing version. A retry may be a no-op only when the exact expected wheel and sdist filenames and SHA-256 hashes already match PyPI; mismatches fail closed.
- After upload, verify PyPI project metadata, release files, hashes, provenance, and clean-index installation before claiming publication.

## Alternatives considered

- **GitHub Release assets only:** useful for offline bundles and checksums, but does not provide the conventional `pip install` experience or standard Python index resolution.
- **Publish the Collector to PyPI:** rejected because the Collector is a deployable service/runtime, not a library import. GHCR remains the correct OCI channel.
- **One monolithic Python distribution:** rejected because it would increase installation size and force unrelated integrations/frameworks onto core consumers.
- **Mandatory framework dependencies:** rejected because LangChain, Langflow, and OpenTelemetry are optional integration surfaces and must remain lazy/isolated.
- **Long-lived PyPI API token secrets:** rejected in favor of OIDC Trusted Publishing and short-lived scoped credentials.

## Consequences

- P0 installation commands are `pip install prefetchguard-core` and `pip install prefetchguard-policy`; callers using the policy-to-core adapter install `prefetchguard-policy[core]`.
- The first publication targets version `1.1.1`, provided project names are available and the owner has configured the two trusted publishers.
- P1/P2 distributions remain available from the source repository until their own release gates pass.
- GHCR image release, visibility, and container installation remain independent of PyPI publication.
- Published artifacts must retain the MIT license notice and must not claim external production qualification or customer acceptance.

## Security, privacy, and operational implications

The core package remains offline-capable and has no runtime dependencies. Policy evaluation uses only its declared PyYAML/jsonschema dependencies. The publisher workflow uses read-only permissions for build and narrowly scoped OIDC permission for upload. The original reviewer-approval model described here was removed by ADR-013; the current per-project OIDC deployment controls are recorded there. No secrets, prompts, document contents, embeddings, or customer data are introduced into package metadata or release artifacts.

## Validation evidence and review triggers

Adversarial guard tests reject mismatched release tags, unprotected refs, non-main manual dispatch, P0 source changes during the initial repack, malformed project manifests, incomplete wheel/sdist pairs, mismatched existing PyPI hashes, and missing reviewer/deployment environment protections.

The P0 qualification workflow builds wheels and source distributions on Python 3.10–3.13, validates metadata, installs both artifact types in isolated environments, and runs the existing package tests. This is repository-owned package evidence only.

At ADR-012's initial acceptance time, PyPI publication was **not yet verified**; subsequent publication and read-back evidence is recorded in ADR-013. GH-013 inventory (#4952) found only the active branch ruleset `default-branch-protection` (ID `28369706`) and no protected `v*` tag ruleset; GH-014 mutation is unavailable under the current central App permission set. The target release policy also requires a dedicated single-repository Release App; its installation and permission scope remain an owner-controlled prerequisite and are not inferred from the central Gateway App. It remains contingent on owner-controlled project-name and Trusted Publisher configuration, the protected GitHub Environment, successful OIDC upload, and public PyPI read-back. Revisit this ADR if package boundaries, supported Python versions, license, version policy, or publication trust model changes.
