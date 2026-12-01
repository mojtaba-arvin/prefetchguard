# Branch cleanup audit — refreshed 2026-12-01

**Work item:** [#142](https://github.com/mojtaba-arvin/prefetchguard/issues/142)  
**Audit base:** `main` at `76f1c5914ede4a0a181edd3a20869d1b040876dd`  
**Scope:** Remote branch inventory, exact merged-PR head matching, and safe deletion candidates.

## Inventory result

- 81 remote branches were returned by the GitHub branches API.
- `main` is the only protected branch.
- 48 non-main branches are confirmed safe deletion candidates: each branch's current tip SHA exactly matches the head SHA of at least one PR with a non-null `merged_at` timestamp. Matching is by exact commit SHA, not only branch name; this correctly includes duplicate branch names whose tips are already merged through another PR.
- 32 other non-main branches are deliberately retained: their current tip is not proven to match any merged PR head. Several map to closed-but-unmerged PRs, and some have no merged-PR match. A closed PR is not proof of merge.
- No branch was deleted by this audit. The GitHub integration has no branch-delete action; the exact commands are below.
- Re-run the inventory immediately before deletion because branch state can change after this snapshot.

## Confirmed safe candidates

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

## Safe deletion commands

Each command targets only a branch whose current tip exactly matches a merged PR head at this audit snapshot. Run only if you intend to delete that exact remote branch. The commands do not touch `main` or any retained branch.

```sh
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-11-monorepo-bootstrap-clean
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-branch-workflow
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-clean-format
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-finalized
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-v1-rc1-final
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-v1-rc1-verified
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-98-mcp-standalone-package
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-149-stable-v1-0-0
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
```

## Retention rules

- Keep `main` (protected).
- Keep all branches whose tips do not exactly match a merged PR head, including branches tied to closed-but-unmerged PRs.
- Keep the active release workflow branch `build/issue-33-release-v1.0.0`; it contains an additional release-run record commit and is not the tag target. The published stable tag `v1.0.0` points to `5b4908b2ed336e00da29414ad7dabf60a3bec594`.
- Keep the open PR branch `docs/issue-149-ga-release-record` until PR #155 is merged (now merged; re-audit it as a candidate on the next inventory).
- The old branch `release/issue-149-stable-v1.0.0` is safe because its tip SHA exactly matches the head SHA of merged PR #151, despite its own PR #150 having been closed unmerged.
- Stable release `v1.0.0` is published as a non-prerelease at `5b4908b2ed336e00da29414ad7dabf60a3bec594`; `v1.0.0-rc.1` remains unchanged at `174d09ef4743829ae35726f61771b352d775363c`.
