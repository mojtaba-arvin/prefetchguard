# Branch cleanup audit — final refresh 2026-12-01

**Work item:** [#142](https://github.com/mojtaba-arvin/prefetchguard/issues/142)  
**Audit base:** `main` at `dc91f6258a0fc87f859731390a51ee99c5505d9f`

## Inventory result

- 84 remote branches were returned by the GitHub branches API.
- `main` is the only protected branch.
- 52 non-main branches are confirmed safe by exact current branch-tip SHA matching a merged PR head SHA.
- One additional branch, `build/issue-33-release-v1.0.0`, is safe by a direct ancestry/diff check: it is exactly one commit ahead of release commit `5b4908b2ed336e00da29414ad7dabf60a3bec594`, and its only added file is `release/v1.0.0-ga-promotion.md`. The final stable release record is already merged in PR #155, so this branch's sole commit is redundant.
- 30 other non-main branches are deliberately retained because their current tip is not proven to be merged or redundant. Several map to closed-but-unmerged PRs. A closed PR is not proof of merge.
- No branch was deleted by this audit. Re-run the inventory immediately before deletion.

## Confirmed safe candidates — merged PR head matches

| Branch | Merged PR |
|---|---:|
| `build/issue-11-monorepo-bootstrap-clean` | #52 |
| `build/issue-33-release-branch-workflow` | #127 |
| `build/issue-33-release-readiness-clean-format` | #123 |
| `build/issue-33-release-readiness-finalized` | #123 |
| `build/issue-33-v1-rc1-final` | #126 |
| `build/issue-33-v1-rc1-verified` | #126 |
| `build/issue-98-mcp-standalone-package` | #100 |
| `build/issue-149-stable-v1-0-0` | #151 |
| `build/issue-154-release-branch-naming` | #157 |
| `build/issue-158-idempotent-release-publish` | #159 |
| `chore/issue-55-python-formatting` | #56 |
| `chore/issue-55-python-formatting-v3` | #60 |
| `ci/issue-90-commit-style-type` | #91 |
| `ci/issue-95-security-branch-prefix` | #96 |
| `docs/issue-31-adoption-guides` | #97 |
| `docs/issue-31-operator-troubleshooting-v2` | #105 |
| `docs/issue-130-operator-agreement-template` | #144 |
| `docs/issue-131-pilot-environment-inventory` | #145 |
| `docs/issue-132-pilot-workload-protocol` | #143 |
| `docs/issue-133-anythingllm-hook-assessment` | #146 |
| `docs/issue-133-prefetch-boundary-audit` | #153 |
| `docs/issue-134-collector-deployment-runbook` | #147 |
| `docs/issue-135-pilot-safety-policy-template` | #148 |
| `docs/issue-142-branch-audit` | #152 |
| `docs/issue-142-branch-audit-refresh` | #156 |
| `docs/issue-149-ga-release-record` | #155 |
| `feat/issue-12-python-sdk-v2` | #71 |
| `feat/issue-13-typescript-sdk-rebased` | #65 |
| `feat/issue-14-policy-evaluator-clean` | #75 |
| `feat/issue-15-provenance-v2` | #72 |
| `feat/issue-17-opentelemetry-exporter` | #69 |
| `feat/issue-18-langchain-adapter` | #85 |
| `feat/issue-19-mcp-middleware` | #83 |
| `feat/issue-20-synthetic-erp-workload` | #74 |
| `feat/issue-21-collector-api` | #77 |
| `feat/issue-22-readonly-dashboard` | #81 |
| `feat/issue-23-operational-metrics` | #79 |
| `feat/issue-24-audit-export` | #87 |
| `feat/issue-25-policy-alerts` | #88 |
| `feat/issue-26-comparative-evaluation` | #89 |
| `feat/issue-28-offline-deployment` | #93 |
| `feat/issue-32-evidence-artifact-and-corrections` | #107 |
| `feat/issue-102-benchmark-evidence-bundles` | #106 |
| `fix/issue-50-privacy-test-lint` | #51 |
| `fix/issue-50-privacy-test-lint-v2` | #54 |
| `perf/issue-27-decision-overhead-benchmark` | #92 |
| `release/issue-149-stable-v1.0.0` | #151 |
| `security/issue-29-runtime-hardening` | #94 |
| `test/issue-30-cross-language-acceptance` | #99 |
| `test/issue-30-synthetic-erp-acceptance-final` | #113 |
| `test/issue-30-synthetic-erp-acceptance-rerun` | #113 |
| `test/issue-32-evidence-integrity` | #101 |

## Additional safe candidate — redundant release-only commit

- `build/issue-33-release-v1.0.0` — one commit ahead of the published release commit, adding only `release/v1.0.0-ga-promotion.md`. The final release evidence is in merged PR #155 and the published release tag is unchanged. This branch is no longer needed.

## Safe deletion commands

Each command targets a branch whose tip is proven merged or whose sole commit is explicitly documented as redundant above. Run only if you intend to delete that exact remote branch. These commands do not touch `main` or any retained branch.

```sh
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-11-monorepo-bootstrap-clean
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
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-149-ga-release-record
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
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-v1.0.0
```

## Retention rules

- Keep `main` (protected).
- Keep all 30 branches whose tips do not match any merged PR head and whose unique commits have not been proven redundant.
- Keep `build/issue-33-release-v1.0.0-rc.1`; it has no merged-PR match and was not proven redundant.
- Keep `build/issue-154-release-branch-naming` and `build/issue-158-idempotent-release-publish` only if their PRs are not yet merged; both are now merged and are included in the safe list above.
- Stable release `v1.0.0` is published as a non-prerelease at `5b4908b2ed336e00da29414ad7dabf60a3bec594`; `v1.0.0-rc.1` remains unchanged at `174d09ef4743829ae35726f61771b352d775363c`.
