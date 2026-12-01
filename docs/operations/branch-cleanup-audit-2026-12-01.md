# Branch cleanup audit — 2026-12-01

**Work item:** [#142](https://github.com/mojtaba-arvin/prefetchguard/issues/142)  
**Audit base:** `main` at `65d923712b9e8287a8826a7ffb5b1b63caa51631`  
**Scope:** Remote branch inventory, exact merged-PR head matching, and safe deletion candidates.

## Inventory result

- 77 remote branches were returned by the GitHub branches API.
- `main` is the only protected branch.
- 41 non-main branches are confirmed safe deletion candidates: each branch tip SHA exactly matches the head SHA of a PR with a non-null `merged_at` timestamp.
- 35 other non-main branches are deliberately retained: their current tip is not proven to be the exact head of a merged PR. Several map to closed-but-unmerged PRs, and some have no merged-PR match. A closed PR is not proof of merge.
- No branch was deleted by this audit. The available repository integration does not expose branch deletion; use the commands below only after checking the exact branch name.

## Confirmed safe candidates

| Branch | Merged PR | Branch tip SHA |
|---|---:|---|
| `build/issue-11-monorepo-bootstrap-clean` | #52 | `ae9fb6b48e79e835101aaecf9f1d295119c5317b` |
| `build/issue-33-release-branch-workflow` | #127 | `a72f77ff8f86793c788de64067c3cbf3dc6c4239` |
| `build/issue-33-release-readiness-clean-format` | #123 | `f761808d016bacdae7159a6f9b75a4787f31bf89` |
| `build/issue-33-v1-rc1-final` | #126 | `cf465786dc96c86140bb71ba6d47da10162a8320` |
| `build/issue-98-mcp-standalone-package` | #100 | `54852e44f334fe28e42ce2e7cf2a6b9e273b3d05` |
| `chore/issue-55-python-formatting` | #56 | `9f3c6245978276ae50aa977ffd00381bfdc0ab1f` |
| `chore/issue-55-python-formatting-v3` | #60 | `f2250fa977d2768e573ecc867a350b1f603d57bc` |
| `ci/issue-90-commit-style-type` | #91 | `0a0e02aee129b942f6b43e09629185f18a40dc5d` |
| `ci/issue-95-security-branch-prefix` | #96 | `239b6292bf8284e187fb5df6e162d5c410448118` |
| `docs/issue-31-adoption-guides` | #97 | `476622a9015c4033e5a6dd8a8c8c4049d18a48a7` |
| `docs/issue-31-operator-troubleshooting-v2` | #105 | `0d388f5344dd4985700e15cdeb1edf592606a115` |
| `docs/issue-130-operator-agreement-template` | #144 | `43def6ae31bc1841804b93f948da18817eecb311` |
| `docs/issue-131-pilot-environment-inventory` | #145 | `9d2be724cab6179e1be5b42f294f6b3316bdc8a0` |
| `docs/issue-132-pilot-workload-protocol` | #143 | `92e7f2d8d4347304fdf5ea95a5ea66adba6b8dfa` |
| `docs/issue-133-anythingllm-hook-assessment` | #146 | `c4ad612a6b932005d00de3256bfc16ee85778c20` |
| `docs/issue-134-collector-deployment-runbook` | #147 | `1953e1f00bacab3f52437384955f531be4fa5547` |
| `docs/issue-135-pilot-safety-policy-template` | #148 | `13512aa0a588b7dd9c47060fd6b564ce4fecb3c8` |
| `feat/issue-12-python-sdk-v2` | #71 | `1555089b47c0380c674b1a66baa0c4a8bf5e4cba` |
| `feat/issue-13-typescript-sdk-rebased` | #65 | `73876c89f38a19c544026b21289a6c05c24b5a32` |
| `feat/issue-14-policy-evaluator-clean` | #75 | `d61e6fc71b7e8e3170fdc9f431f9b9c5026f49d3` |
| `feat/issue-15-provenance-v2` | #72 | `616b004e7abcfa77fe3c735c88bbbe5dbc3a626a` |
| `feat/issue-17-opentelemetry-exporter` | #69 | `ce2d10b3d11c5c96187f3cd71ff4e38d051e90d7` |
| `feat/issue-18-langchain-adapter` | #85 | `b2b1fcdd86b0a7ad1579798d6c356a142b3745c9` |
| `feat/issue-19-mcp-middleware` | #83 | `f7006d63cf559d67f710d118ecc5b37826ee1b70` |
| `feat/issue-20-synthetic-erp-workload` | #74 | `86382c3b8d0d2d1964e6176e049206ab7e1516ea` |
| `feat/issue-21-collector-api` | #77 | `b4c3d3ec99b453be2587acad01caefdf019d8e6f` |
| `feat/issue-22-readonly-dashboard` | #81 | `2e501f2babc85a5f197e00d9d568a404b6571aee` |
| `feat/issue-23-operational-metrics` | #79 | `afd628375aff871f1ca46892472d41fea42bde4e` |
| `feat/issue-24-audit-export` | #87 | `063a90851f8d9b73f005a759ecf6497591fb931b` |
| `feat/issue-25-policy-alerts` | #88 | `c6aaec78b180ffcca16312821daadf9fad3dc602` |
| `feat/issue-26-comparative-evaluation` | #89 | `8d5c996de0ab7b5e2a1327d878fa6c977dcdb98c` |
| `feat/issue-28-offline-deployment` | #93 | `16309dfdbacd3554957c286274f0a4314c813332` |
| `feat/issue-32-evidence-artifact-and-corrections` | #107 | `3c955ead256c8780d2d69fd8fce1e1f5b8a45d8c` |
| `feat/issue-102-benchmark-evidence-bundles` | #106 | `f9b2477ce1552a4f6f57672fee11bf679d4dd871` |
| `fix/issue-50-privacy-test-lint` | #51 | `f13e4a5c11071f56c740afe6edaa882827d28d1e` |
| `fix/issue-50-privacy-test-lint-v2` | #54 | `d99a56c4b5a5e5f56dea6a5a24016ca34f1a341c` |
| `perf/issue-27-decision-overhead-benchmark` | #92 | `3292517b4833ee8caf31049228e31f6fdc486c9c` |
| `security/issue-29-runtime-hardening` | #94 | `957f57f39ec8ba0e247d7e8f3b87ae6523d46e32` |
| `test/issue-30-cross-language-acceptance` | #99 | `5050e1912ee4bcfa53bb7733a15eeff2778bf2e3` |
| `test/issue-30-synthetic-erp-acceptance-rerun` | #113 | `e72edf541e7c1c72e11226c7458e80750b1ca0c2` |
| `test/issue-32-evidence-integrity` | #101 | `66165cca7bc7752623fce9cb077c9b9d97ae6e4a` |

## Safe deletion commands

Each command below targets only a branch whose current tip exactly matches a merged PR head. These branches are no longer needed for the merged work. Run only if you intend to delete that exact remote branch.

```sh
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-11-monorepo-bootstrap-clean
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-branch-workflow
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-clean-format
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-v1-rc1-final
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-98-mcp-standalone-package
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
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-134-collector-deployment-runbook
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-135-pilot-safety-policy-template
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
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/security/issue-29-runtime-hardening
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-30-cross-language-acceptance
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-30-synthetic-erp-acceptance-rerun
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-32-evidence-integrity
```

## Retention rules

- Keep `main` (protected).
- Keep all branches associated with open PRs, including `build/issue-149-stable-v1-0-0`, and the in-progress pilot docs PR branches until their PRs merge.
- Keep branches whose PRs are closed without a merge timestamp or whose branch tip differs from the merged PR head.
- Keep branches without a proven merged-PR mapping until ancestry and unique commits are inspected.
- After PR #151 merges, the duplicate old branch `release/issue-149-stable-v1.0.0` can be reconsidered; it is not included in this safe list because its PR #150 was closed unmerged.
- The only current GitHub Release/tag is `v1.0.0-rc.1` at `174d09ef4743829ae35726f61771b352d775363c`; it was not changed by this audit.
