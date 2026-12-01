# Branch cleanup audit — current verified refresh 2026-12-01

**Work item:** [#142](https://github.com/mojtaba-arvin/prefetchguard/issues/142)  
**Audit base:** `main` at `d730494fc9369c58988fcbc49a053101bb398f03`

## Inventory result

Fresh verification against `main` confirmed all 55 merged-PR-head matches, all 11 ancestry-proven branches (`ahead_by=0`), and both redundant one-commit branches. The #162 branch adds one more exact merged-PR-head match, producing 68 safe candidates. The active #164 branch is retained.

- 89 remote branches were present at this snapshot (including protected `main`).
- 55 non-main branches have a current tip SHA exactly matching a merged PR head (including the completed candidate-selection PR #163).
- 11 additional branches have `ahead_by=0` against `main`; their tips are already ancestors of main despite their original PRs being closed unmerged. They contain no commits absent from main.
- Two additional one-commit branches are explicitly redundant:
  - `build/issue-33-release-v1.0.0`: only adds `release/v1.0.0-ga-promotion.md`; the authoritative final release record is merged in PR #155.
  - `build/issue-158-release-v1-0-0`: only adds the temporary dry-run note; run #46569743010 completed the fail-closed mismatch check and made no release/tag mutation.
- 20 other non-main branches are retained: 19 legacy branches with unique commits/files not proven to be superseded, plus the active audit branch for PR #166. Their PRs may be closed, but their work is not assumed merged.
- `main` is the only protected branch. No branch was deleted by this audit.

## Confirmed safe by merged PR head SHA

| Branch | Proof |
|---|---|
| `build/issue-11-monorepo-bootstrap-clean` | merged PR #52 |
| `build/issue-33-release-branch-workflow` | merged PR #127 |
| `build/issue-33-release-readiness-clean-format` | merged PR #123 |
| `build/issue-33-release-readiness-finalized` | merged PR #123 |
| `build/issue-33-v1-rc1-final` | merged PR #126 |
| `build/issue-33-v1-rc1-verified` | merged PR #126 |
| `build/issue-98-mcp-standalone-package` | merged PR #100 |
| `build/issue-149-stable-v1-0-0` | merged PR #151 |
| `build/issue-154-release-branch-naming` | merged PR #157 |
| `build/issue-158-idempotent-release-publish` | merged PR #159 |
| `chore/issue-55-python-formatting` | merged PR #56 |
| `chore/issue-55-python-formatting-v3` | merged PR #60 |
| `ci/issue-90-commit-style-type` | merged PR #91 |
| `ci/issue-95-security-branch-prefix` | merged PR #96 |
| `docs/issue-31-adoption-guides` | merged PR #97 |
| `docs/issue-31-operator-troubleshooting-v2` | merged PR #105 |
| `docs/issue-130-operator-agreement-template` | merged PR #144 |
| `docs/issue-131-pilot-environment-inventory` | merged PR #145 |
| `docs/issue-132-pilot-workload-protocol` | merged PR #143 |
| `docs/issue-133-anythingllm-hook-assessment` | merged PR #146 |
| `docs/issue-133-prefetch-boundary-audit` | merged PR #153 |
| `docs/issue-134-collector-deployment-runbook` | merged PR #147 |
| `docs/issue-135-pilot-safety-policy-template` | merged PR #148 |
| `docs/issue-142-branch-audit` | merged PR #152 |
| `docs/issue-142-branch-audit-refresh` | merged PR #156 |
| `docs/issue-142-branch-audit-final` | merged PR #160 |
| `docs/issue-149-ga-release-record` | merged PR #155 |
| `docs/issue-162-pilot-candidate-selection` | merged PR #163 |
| `fix/issue-164-bound-telemetry-callbacks` | merged PR #165 |
| `feat/issue-12-python-sdk-v2` | merged PR #71 |
| `feat/issue-13-typescript-sdk-rebased` | merged PR #65 |
| `feat/issue-14-policy-evaluator-clean` | merged PR #75 |
| `feat/issue-15-provenance-v2` | merged PR #72 |
| `feat/issue-17-opentelemetry-exporter` | merged PR #69 |
| `feat/issue-18-langchain-adapter` | merged PR #85 |
| `feat/issue-19-mcp-middleware` | merged PR #83 |
| `feat/issue-20-synthetic-erp-workload` | merged PR #74 |
| `feat/issue-21-collector-api` | merged PR #77 |
| `feat/issue-22-readonly-dashboard` | merged PR #81 |
| `feat/issue-23-operational-metrics` | merged PR #79 |
| `feat/issue-24-audit-export` | merged PR #87 |
| `feat/issue-25-policy-alerts` | merged PR #88 |
| `feat/issue-26-comparative-evaluation` | merged PR #89 |
| `feat/issue-28-offline-deployment` | merged PR #93 |
| `feat/issue-32-evidence-artifact-and-corrections` | merged PR #107 |
| `feat/issue-102-benchmark-evidence-bundles` | merged PR #106 |
| `fix/issue-50-privacy-test-lint` | merged PR #51 |
| `fix/issue-50-privacy-test-lint-v2` | merged PR #54 |
| `perf/issue-27-decision-overhead-benchmark` | merged PR #92 |
| `release/issue-149-stable-v1.0.0` | merged PR #151 |
| `security/issue-29-runtime-hardening` | merged PR #94 |
| `test/issue-30-cross-language-acceptance` | merged PR #99 |
| `test/issue-30-synthetic-erp-acceptance-final` | merged PR #113 |
| `test/issue-30-synthetic-erp-acceptance-rerun` | merged PR #113 |
| `test/issue-32-evidence-integrity` | merged PR #101 |

## Confirmed safe by ancestry (zero commits ahead of main)

| Branch | Proof |
|---|---|
| `build/issue-33-release-readiness` | `ahead_by=0`; tip is ancestor of main |
| `build/issue-33-release-readiness-final-checks` | `ahead_by=0`; tip is ancestor of main |
| `build/issue-33-release-readiness-final-ci` | `ahead_by=0`; tip is ancestor of main |
| `build/issue-33-release-readiness-final-import-fix` | `ahead_by=0`; tip is ancestor of main |
| `build/issue-33-release-readiness-final-lint` | `ahead_by=0`; tip is ancestor of main |
| `build/issue-33-release-readiness-final-lint-py310` | `ahead_by=0`; tip is ancestor of main |
| `build/issue-33-release-readiness-release-gate` | `ahead_by=0`; tip is ancestor of main |
| `build/issue-33-release-readiness-ruff-fix` | `ahead_by=0`; tip is ancestor of main |
| `build/issue-33-release-readiness-verification` | `ahead_by=0`; tip is ancestor of main |
| `build/issue-33-v1-rc1` | `ahead_by=0`; tip is ancestor of main |
| `test/issue-30-synthetic-erp-acceptance-v2` | `ahead_by=0`; tip is ancestor of main |

## Additional safe one-commit branches

- `build/issue-33-release-v1.0.0` — only added `release/v1.0.0-ga-promotion.md`; superseded by merged PR #155.
- `build/issue-158-release-v1-0-0` — only added `release/issue-158-idempotency-dry-run.md`; dry-run #46569743010 completed with the expected mismatch guard and did not mutate the stable release.
- `docs/issue-162-pilot-candidate-selection` — current tip exactly matches the merged PR #163 head SHA `7c0d1ebcca5f5acd65867d3e3b9c95b89bf5c25d`.
- `fix/issue-164-bound-telemetry-callbacks` — current tip exactly matches the merged PR #165 head SHA `ecc0dd30eab92c597cd9933c80fd094de2f72673`.

## Retained branches — unique work not proven merged

- `build/issue-11-monorepo-bootstrap`
- `build/issue-11-monorepo-bootstrap-v2`
- `build/issue-11-monorepo-bootstrap-v3`
- `build/issue-33-release-readiness-final`
- `build/issue-33-release-v1.0.0-rc.1`
- `docs/issue-6-architecture-rfc`
- `docs/issue-7-threat-model-privacy`
- `docs/issue-31-operator-troubleshooting`
- `feat/issue-8-decision-schema`
- `feat/issue-12-python-sdk`
- `feat/issue-12-python-sdk-clean`
- `feat/issue-12-python-sdk-ready`
- `feat/issue-12-python-sdk-rebased`
- `feat/issue-13-typescript-sdk`
- `feat/issue-14-deterministic-policy-evaluator`
- `feat/issue-14-deterministic-policy-evaluator-rebased`
- `feat/issue-14-policy-evaluator-v2`
- `feat/issue-15-provenance-builder-validator`
- `test/issue-30-synthetic-erp-adapter-flow`
- `docs/issue-142-branch-audit-current` (active PR #166; preserve)

## Safe deletion commands

The commands below target only the 68 confirmed-safe branches. Re-run a fresh branch inventory before execution; do not delete any branch that has since received new commits or an open PR.

```sh
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-branch-workflow
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-clean-format
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-finalized
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-v1-rc1-final
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-v1-rc1-verified
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-98-mcp-standalone-package
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-149-stable-v1-0-0
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-154-release-branch-naming
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-158-idempotent-release-publish
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/chore/issue-55-python-formatting
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/chore/issue-55-python-formatting-v3
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/ci/issue-90-commit-style-type
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/ci/issue-95-security-branch-prefix
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-31-adoption-guides
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-31-operator-troubleshooting-v2
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-130-operator-agreement-template
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-131-pilot-environment-inventory
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-132-pilot-workload-protocol
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-133-anythingllm-hook-assessment
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-133-prefetch-boundary-audit
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-134-collector-deployment-runbook
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-135-pilot-safety-policy-template
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-142-branch-audit
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-142-branch-audit-refresh
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-142-branch-audit-final
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-149-ga-release-record
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-162-pilot-candidate-selection
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/fix/issue-164-bound-telemetry-callbacks
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-12-python-sdk-v2
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-13-typescript-sdk-rebased
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-14-policy-evaluator-clean
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-15-provenance-v2
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-17-opentelemetry-exporter
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-18-langchain-adapter
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-19-mcp-middleware
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-20-synthetic-erp-workload
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-21-collector-api
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-22-readonly-dashboard
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-23-operational-metrics
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-24-audit-export
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-25-policy-alerts
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-26-comparative-evaluation
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-28-offline-deployment
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-32-evidence-artifact-and-corrections
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-102-benchmark-evidence-bundles
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/fix/issue-50-privacy-test-lint
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/fix/issue-50-privacy-test-lint-v2
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/perf/issue-27-decision-overhead-benchmark
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/release/issue-149-stable-v1.0.0
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/security/issue-29-runtime-hardening
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-30-cross-language-acceptance
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-30-synthetic-erp-acceptance-final
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-30-synthetic-erp-acceptance-rerun
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-32-evidence-integrity
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-final-checks
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-final-ci
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-final-import-fix
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-final-lint
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-final-lint-py310
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-release-gate
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-ruff-fix
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-verification
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-v1-rc1
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-30-synthetic-erp-acceptance-v2
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-v1.0.0
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-158-release-v1-0-0
```

## Release integrity

- Stable `v1.0.0` is a non-prerelease at `5b4908b2ed336e00da29414ad7dabf60a3bec594`.
- `v1.0.0-rc.1` remains unchanged at `174d09ef4743829ae35726f61771b352d775363c`.
- The duplicate release dry-run correctly rejected a different commit and did not alter either release.


## Live refresh after PR #168 work started — 2026-12-01

- `main` remains `23e6ebc5d641de8ca54e53dc043c4ce2370f78de` and is protected.
- GitHub's repository metadata currently reports `delete_branch_on_merge=false`. Merging a PR therefore does **not** guarantee its head branch will be deleted automatically; each ref must be rechecked explicitly.
- The current REST branch inventory contains 89 refs: 68 existing refs named by the safe-deletion commands above, 19 legacy branches with unique/unproven work (preserve), protected `main`, and the active `fix/issue-167-bound-policy-evaluation` branch (preserve while PR #168 is open).
- All 68 existing deletion commands still resolve to branch refs. The former `docs/issue-142-branch-audit-current` ref is no longer present, so do not issue its earlier extra deletion command.
- The merged #164 implementation branch remains among the 68 safe candidates because its head was merged by PR #165; do not delete any of the 19 preserved legacy refs.
- No branch refs were deleted by this refresh. This is a verified candidate inventory, not a deletion result.


## Live refresh — current branch inventory

- A fresh branch search returned 87 refs: 67 of the 68 previously listed deletion candidates remain present, 19 preserved legacy/unique-work refs remain, and `main` is present.
- `build/issue-11-monorepo-bootstrap-clean` is already absent. Its previously listed DELETE command has been removed; do not attempt to delete it.
- The other 67 deletion candidates still exist. The 19 preserved branches remain outside the deletion list.
- PR #165 is merged at `d730494fc9369c58988fcbc49a053101bb398f03`; its merged head branch `fix/issue-164-bound-telemetry-callbacks` remains among the safe deletion candidates.
- PR #171 is merged at `a7f884fd258e9c344a840212be2ccc50ad15a530`; its head branch is absent from the current inventory.
- No branch refs were deleted by this refresh. Execute the remaining commands only after an immediate fresh tip/inventory check; preserve all 19 retained branches and `main`.
