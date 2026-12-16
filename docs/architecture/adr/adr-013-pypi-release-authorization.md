# ADR-013: Exact-tag PyPI publication and per-project OIDC controls

- **Status:** Accepted
- **Date:** 2026-12-13
- **Decision owner:** Repository owner
- **Related issues:** [#377](https://github.com/mojtaba-arvin/prefetchguard/issues/377), [#391](https://github.com/mojtaba-arvin/prefetchguard/issues/391)
- **Supersedes:** The initial-source and release-authorization clauses of ADR-012 only. ADR-012's PyPI/GHCR distribution boundary and P0/P1/P2 package tiers remain accepted.

## Context

The PyPI release workflow evolved after ADR-012 was accepted. PR #383 separated the two P0 publication jobs and their OIDC Environments. PR #384 removed the independent human-approval Environment. PR #386 removed the dedicated single-repository Release App prerequisite and aligned the consumer Gateway contract. The original ADR and release-readiness document still described the superseded controls and an initial packaging-only repack from `main`.

The exact-tag workflow exposed a release-source mismatch: immutable tag `v1.1.1` predates the policy package's optional `[core]` extra, and its published metadata cannot be changed in place. Follow-up #391 resolved this with a new stable P0 release, `v1.1.2`, whose exact tag includes the matching core extra and aligned package metadata. The `v1.1.1` tag and files remain immutable.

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
- Stable tag `v1.1.2` targets exact source commit `1ddd48d053c2a75e62960a78d68e26b6a67f287c`; its GitHub Release is published.
- Publish run [#49153888375](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49153888375) uploaded both P0 wheel/sdist pairs through separate OIDC Environments and verified exact PyPI JSON API file hashes. Its first pip install attempt preceded Simple-index propagation.
- PR #396 added bounded PyPI Simple-index retries. A subsequent publisher retry [#49154739940](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49154739940) failed closed on rebuilt-artifact hash mismatch before upload; no published file was overwritten.
- PR #397 added a read-only install verifier. Run [#49155418332](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49155418332) installed core 1.1.2, policy 1.1.2, and policy `[core]` 1.1.2 from the public index, asserted imports/versions, and passed `pip check`. Issue #391 is complete.
- P1/P2 packages remain unpublished until their separate qualification criteria pass. A PyPI package release does not establish external production qualification or customer acceptance.

## Security, privacy, and operational implications

The build job retains read-only repository permissions. Only the two publish jobs receive `id-token: write`, each scoped to its matching PyPI Environment. No long-lived PyPI API token is created or stored. The workflow fails closed on unprotected refs, missing Environment deployment policies, mismatched source/workflow SHAs, missing artifacts, or existing-version hash mismatches. Gateway authorization is evaluated independently from PyPI Trusted Publisher identity; success in one does not imply permission in the other.

## Validation evidence and review triggers

- PR #383 separated the two P0 publication jobs and their OIDC Environments.
- PR #384 removed the independent approval gate.
- PR #386 updated the consumer Gateway contract and removed the dedicated Release App prerequisite.
- GH-013 inventory [#5209](https://github.com/mojtaba-arvin/github-agent-gateway/issues/5209) and read-back [#5211](https://github.com/mojtaba-arvin/github-agent-gateway/issues/5211) verified active `protect-version-tags` ruleset ID `29419317`, target `tag`, include `refs/tags/v*`, update/deletion rules, and `current_user_can_bypass: never`.
- GH-022 requalification [#5244](https://github.com/mojtaba-arvin/github-agent-gateway/issues/5244) verified the exact target and App installation `189590100` with `actions:write`, `administration:write`, `contents:write`, and `metadata:read`. GH-007 tag creation and GH-008 release creation were executed for v1.1.2; GH-001 dispatched the standalone verifier and its target run was read back.
- **GH-005 branch deletion is permission-qualified for this exact PrefetchGuard installation.** The latest Gateway GH-022 attestation [#6506](https://github.com/mojtaba-arvin/github-agent-gateway/issues/6506) returned `GATEWAY_INSTANCE_QUALIFIED` using Gateway repository `mojtaba-arvin/github-agent-gateway`, immutable pin `72b81a9ec8310aa73dbd326dd56f411b64bac384`, skill `0.1.0-rc.5`, App `6081322` / installation `189590100`, and verified grants `actions:read`, `administration:read`, `contents:write`, `issues:read`, `metadata:read`, and `pull_requests:read`. The attestation identifies target repository ID `1477360575` and digest `sha256:773cd591e94bd2371a8f9fcc1d60fbb5068dbaffa65a5da4b5a71ede9bfcc8c3`. GH-005 request [#6536](https://github.com/mojtaba-arvin/github-agent-gateway/issues/6536), executed by queue run [#49506706817](https://github.com/mojtaba-arvin/github-agent-gateway/actions/runs/49506706817), successfully deleted `docs/issue-483-align-langflow-qualification` at expected SHA `8ec95576c308e8111bfea0143c9b125de687da9f`; the Gateway confirmed the expected-SHA guard, preserved changed paths, and no unique content discarded. Independent target read-back confirmed only `main` remains and the merged replacement content is present on `main`. This is per-operation evidence, not blanket authorization for future refs. GitHub's delete-ref endpoint does not provide atomic compare-and-delete (`atomic_sha_guard: false`); every further deletion still requires exact-ref and expected-SHA review, a per-ref race-window acknowledgement, terminal Gateway result, and target read-back. Do not broaden the central all-repository App or bypass Gateway.

Revisit this ADR if the package distribution boundary, publisher identity model, OIDC Environment model, Gateway permission contract, or version/tag immutability policy changes.


## Current Gateway qualification — 2026-12-16

The historical GH-022 pins and attestations above are retained as audit history; they are not the current consumer pin. The target's live `.github/agent-gateway.json` and `.github/agent-gateway-skill.json` agree on immutable Gateway source `02f80f6c40089e7689b4e470c49b1b3289a13084`. At that exact commit, the canonical `skills/github-agent-gateway/SKILL.md` and `VERSION` were read back; `VERSION` is `0.1.0-dev.24`, matching the target lock. The 2026-12-16 operational roadmap records GH-022 qualification #6834 and the exact GH-005 permission qualification #6841 for target repository ID `1477360575`, App `6081322` / installation `189590100`, including `contents:write`, `administration:read`, `pull_requests:read`, `issues:read`, and `actions:read`. The roadmap also records the subsequent branch lifecycle operations #6845 and #6867, including the oversized-compare repair path and expected-SHA/read-after-delete evidence.

This qualification describes the installed Gateway source and permission evidence only. It is not blanket authorization for any future privileged operation: each request still requires its exact registered capability, target eligibility, request/result correlation, per-operation expected-SHA checks where applicable, explicit race-window acknowledgement for ref deletion, terminal Gateway evidence, and independent target read-back. No permissions, repository protections, tags, releases, or product behavior are changed by this documentation update.
