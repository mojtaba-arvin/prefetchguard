# ADR-013: Exact-tag PyPI publication and per-project OIDC controls

- **Status:** Accepted
- **Date:** 2026-12-13
- **Decision owner:** Repository owner
- **Related issues:** [#377](https://github.com/mojtaba-arvin/prefetchguard/issues/377), [#391](https://github.com/mojtaba-arvin/prefetchguard/issues/391)
- **Supersedes:** The initial-source and release-authorization clauses of ADR-012 only. ADR-012's PyPI/GHCR distribution boundary and P0/P1/P2 package tiers remain accepted.

## Context

The PyPI release workflow evolved after ADR-012 was accepted. PR #383 separated the two P0 publication jobs and their OIDC Environments. PR #384 removed the independent human-approval Environment. PR #386 removed the dedicated single-repository Release App prerequisite and aligned the consumer Gateway contract. The original ADR and release-readiness document still described the superseded controls and an initial packaging-only repack from `main`.

The exact-tag workflow and actual publication evidence also exposed a release-source mismatch: the immutable `v1.1.1` tag predates the policy package's optional `[core]` extra, while current `main` contains it. The published `1.1.1` package metadata cannot be changed in place.

## Decision

1. Preserve ADR-012's distribution boundary: publish only qualified reusable Python libraries to PyPI; keep the Collector and other deployable runtime images on GHCR/OCI.
2. Build P0 artifacts from the exact, already-existing version tag. Bind the workflow implementation and source checkout to their exact immutable SHAs. Do not substitute current `main` for the release source.
3. Use GitHub Actions OIDC Trusted Publishing with separate per-project Environments: `pypi` for `prefetchguard-core` and `pypi-policy` for `prefetchguard-policy`. Each Environment must enforce custom deployment policies for protected `main` and protected `v*` refs.
4. Do not require a separate `release-approval` Environment, independent human-approval job, or dedicated single-repository Release App. These were removed by merged PRs #384 and #386. Do not recreate them as assumed prerequisites.
5. Keep the central Gateway App least-privileged. Use GH-001 workflow dispatch only when the exact configured Gateway instance and target installation have the required `actions:write` permission. Use GH-014 only when the exact operation is authorized with `administration:write`. Do not broaden the central all-repository App, bypass Gateway with raw REST/CLI, or install target-local privileged workflows.
6. Protect version tags matching `v*` against updates and deletion without adding bypass actors or weakening default-branch protection. Missing or inaccessible tag governance is a blocker, not evidence that tags are protected.
7. Never overwrite an existing PyPI version. A retry may be a no-op only when both expected wheel and sdist filenames and SHA-256 hashes exactly match the published files. Any mismatch fails closed.
8. Keep the policy-to-core dependency optional. The `prefetchguard-policy[core]` extra must install the matching `prefetchguard-core` version; the base policy package must remain independently installable.

## Consequences

- The existing `v1.1.1` tag, GitHub Release, and PyPI artifacts remain immutable.
- The original upload run [#49135355618](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49135355618) completed both P0 upload steps, but its overall workflow failed during post-upload verification.
- Read-only verifier [#49138508236](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49138508236) matched both published artifact hash sets and passed clean installation/import of both base packages. It failed the `[core]` extra check because the `v1.1.1` source tag does not declare that extra.
- Retry [#49136300978](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49136300978) failed closed at the existing-version/hash guard before upload; no published file was overwritten.
- A new, unused patch version is required to publish the current optional-extra metadata. Issue [#391](https://github.com/mojtaba-arvin/prefetchguard/issues/391) owns version selection, version-coupled metadata, release qualification, and the next P0 publication.
- P1/P2 packages remain unpublished until their separate qualification criteria pass. A PyPI package release does not establish external production qualification or customer acceptance.

## Security, privacy, and operational implications

The build job retains read-only repository permissions. Only the two publish jobs receive `id-token: write`, each scoped to its matching PyPI Environment. No long-lived PyPI API token is created or stored. The workflow fails closed on unprotected refs, missing Environment deployment policies, mismatched source/workflow SHAs, missing artifacts, or existing-version hash mismatches. Gateway authorization is evaluated independently from PyPI Trusted Publisher identity; success in one does not imply permission in the other.

## Validation evidence and review triggers

- PR #383 separated the two P0 publication jobs and their OIDC Environments.
- PR #384 removed the independent approval gate.
- PR #386 updated the consumer Gateway contract and removed the dedicated Release App prerequisite.
- GH-013 inventory in Gateway issue #4952 found no protected `v*` tag ruleset; this remains an owner-controlled prerequisite.
- GH-022 qualification [#5100](https://github.com/mojtaba-arvin/github-agent-gateway/issues/5100) verified this public target, Gateway pin `c12ccf84905e40ab645cc883d153374b1e21260f`, App installation `189590100`, and grants `actions:write`, `administration:write`, `contents:read`, and `metadata:read`. GH-001 workflow dispatch and GH-014 ruleset mutation are permission-qualified.
- GH-013 inventory [#5209](https://github.com/mojtaba-arvin/github-agent-gateway/issues/5209) and read-back [#5211](https://github.com/mojtaba-arvin/github-agent-gateway/issues/5211) verified active `protect-version-tags` ruleset ID `29419317`, target `tag`, include `refs/tags/v*`, update/deletion rules, and `current_user_can_bypass: never`.
- GH-005 branch deletion and GH-007 tag / GH-008 release creation require `contents:write`, which is not granted (the current installation has `contents:read`). GH-005 also requires `pull_requests:read`, `issues:read`, and `actions:read`; the current `actions:write` and `administration:write` grants satisfy the latter read levels, but `contents:write`, `pull_requests:read`, and `issues:read` are absent. Do not broaden the central all-repository App; branch deletion and new release-tag creation remain blocked until an explicitly authorized contents-write route exists.

Revisit this ADR if the package distribution boundary, publisher identity model, OIDC Environment model, Gateway permission contract, or version/tag immutability policy changes.
