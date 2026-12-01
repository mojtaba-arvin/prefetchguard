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

## Safe deletion commands — superseded by authoritative refresh below

The historical commands from the earlier audit are withdrawn. Do not execute that historical list: fresh branch-tip comparisons found 29 branches with unique commits that must be retained. The only current deletion candidates are the 38 branches listed in the authoritative refresh below. Re-run the exact inventory and compare immediately before deleting; any moved tip invalidates its command.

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



## Final squash-aware branch audit — 2026-12-01 (supersedes prior refresh)

Audit base: `main` at `66c8495d5daeaadc6cea4e6daa921058f129b8b5`. Current branch search returned 87 refs. No open PRs exist. The 67 former cleanup candidates were evaluated using both ancestry and merged-PR evidence:

- **38 ancestry-safe branches:** `ahead_by=0`; branch tips are ancestors of main.
- **27 squash-merged branches:** each current branch tip SHA exactly matches the head SHA of its corresponding closed, merged PR. Their commits need not be ancestors of main because the PR was squash-merged; the exact head/merged-PR match proves the work was merged.
- **2 one-commit documentation branches:** their only files were preserved verbatim in merged [PR #174](https://github.com/mojtaba-arvin/prefetchguard/pull/174).
- **19 legacy branches:** preserve; unique/unproven work remains.
- **main:** preserve.

Inventory arithmetic: 38 + 27 + 2 + 19 + 1 = 87. No audited legacy refs have been deleted. Fresh post-merge searches found the PR #173, #174, and #175 head branches absent immediately after merge, so automatic deletion was observed for those merged PR heads. The older `delete_branch_on_merge=false` statement is unconfirmed by current repository metadata and is withdrawn; do not assume merge behavior for unrelated refs without checking.

### Ancestry-safe candidates — exact branch tip SHA

| Branch | Tip SHA | Evidence |
|---|---|---|
| `build/issue-33-release-branch-workflow` | `a72f77ff8f86793c788de64067c3cbf3dc6c4239` | `ahead_by=0`; tip ancestor of main |
| `build/issue-33-release-readiness-clean-format` | `f761808d016bacdae7159a6f9b75a4787f31bf89` | `ahead_by=0`; tip ancestor of main |
| `build/issue-33-release-readiness-finalized` | `f761808d016bacdae7159a6f9b75a4787f31bf89` | `ahead_by=0`; tip ancestor of main |
| `build/issue-33-v1-rc1-final` | `cf465786dc96c86140bb71ba6d47da10162a8320` | `ahead_by=0`; tip ancestor of main |
| `build/issue-33-v1-rc1-verified` | `cf465786dc96c86140bb71ba6d47da10162a8320` | `ahead_by=0`; tip ancestor of main |
| `build/issue-149-stable-v1-0-0` | `2277cfe173f8508dae010d4a0e6beecc63b7df3c` | `ahead_by=0`; tip ancestor of main |
| `build/issue-154-release-branch-naming` | `a974de117762ae636ce119cd1d6e119472e8f041` | `ahead_by=0`; tip ancestor of main |
| `build/issue-158-idempotent-release-publish` | `129149055a0202ec7dbf651e88c8291b905778bf` | `ahead_by=0`; tip ancestor of main |
| `docs/issue-31-operator-troubleshooting-v2` | `0d388f5344dd4985700e15cdeb1edf592606a115` | `ahead_by=0`; tip ancestor of main |
| `docs/issue-130-operator-agreement-template` | `43def6ae31bc1841804b93f948da18817eecb311` | `ahead_by=0`; tip ancestor of main |
| `docs/issue-131-pilot-environment-inventory` | `9d2be724cab6179e1be5b42f294f6b3316bdc8a0` | `ahead_by=0`; tip ancestor of main |
| `docs/issue-132-pilot-workload-protocol` | `92e7f2d8d4347304fdf5ea95a5ea66adba6b8dfa` | `ahead_by=0`; tip ancestor of main |
| `docs/issue-133-anythingllm-hook-assessment` | `c4ad612a6b932005d00de3256bfc16ee85778c20` | `ahead_by=0`; tip ancestor of main |
| `docs/issue-133-prefetch-boundary-audit` | `a8fd6edc6e569d55f74503cbef53d971ff9b21aa` | `ahead_by=0`; tip ancestor of main |
| `docs/issue-134-collector-deployment-runbook` | `1953e1f00bacab3f52437384955f531be4fa5547` | `ahead_by=0`; tip ancestor of main |
| `docs/issue-135-pilot-safety-policy-template` | `13512aa0a588b7dd9c47060fd6b564ce4fecb3c8` | `ahead_by=0`; tip ancestor of main |
| `docs/issue-142-branch-audit` | `7f7d8292228396f156c0143c7918adfe87cb1aa8` | `ahead_by=0`; tip ancestor of main |
| `docs/issue-142-branch-audit-refresh` | `90c2f6de04e3c77a47f96bfbc09a9704f59d3f9a` | `ahead_by=0`; tip ancestor of main |
| `docs/issue-142-branch-audit-final` | `1c4fbe8277603be986fdd3317fbc15442fc5e404` | `ahead_by=0`; tip ancestor of main |
| `docs/issue-149-ga-release-record` | `acb778e8106aa8df34a4528b6279d603ff864ae3` | `ahead_by=0`; tip ancestor of main |
| `docs/issue-162-pilot-candidate-selection` | `7c0d1ebcca5f5acd65867d3e3b9c95b89bf5c25d` | `ahead_by=0`; tip ancestor of main |
| `fix/issue-164-bound-telemetry-callbacks` | `ecc0dd30eab92c597cd9933c80fd094de2f72673` | `ahead_by=0`; tip ancestor of main |
| `feat/issue-32-evidence-artifact-and-corrections` | `3c955ead256c8780d2d69fd8fce1e1f5b8a45d8c` | `ahead_by=0`; tip ancestor of main |
| `feat/issue-102-benchmark-evidence-bundles` | `f9b2477ce1552a4f6f57672fee11bf679d4dd871` | `ahead_by=0`; tip ancestor of main |
| `release/issue-149-stable-v1.0.0` | `2277cfe173f8508dae010d4a0e6beecc63b7df3c` | `ahead_by=0`; tip ancestor of main |
| `test/issue-30-synthetic-erp-acceptance-final` | `e72edf541e7c1c72e11226c7458e80750b1ca0c2` | `ahead_by=0`; tip ancestor of main |
| `test/issue-30-synthetic-erp-acceptance-rerun` | `e72edf541e7c1c72e11226c7458e80750b1ca0c2` | `ahead_by=0`; tip ancestor of main |
| `build/issue-33-release-readiness` | `7bc051ad2d42c52f4b9f0b8f4bc65d945b4b0820` | `ahead_by=0`; tip ancestor of main |
| `build/issue-33-release-readiness-final-checks` | `2270dc1cae2ab045c1f83a41ea1470fd3175a9f2` | `ahead_by=0`; tip ancestor of main |
| `build/issue-33-release-readiness-final-ci` | `51ce27e2ffe26be418e168099e79b901db3255ab` | `ahead_by=0`; tip ancestor of main |
| `build/issue-33-release-readiness-final-import-fix` | `2d6f54ba2bb7d8405cee9b27a7cee4b89537f5b6` | `ahead_by=0`; tip ancestor of main |
| `build/issue-33-release-readiness-final-lint` | `72680a3dd16e705460709ccfe99f72e57bfa3526` | `ahead_by=0`; tip ancestor of main |
| `build/issue-33-release-readiness-final-lint-py310` | `602643b2a9a023d09855084845a3ef0b645e5ac5` | `ahead_by=0`; tip ancestor of main |
| `build/issue-33-release-readiness-release-gate` | `532ca40a62b99406b39fcc3314116ddafa91c9d7` | `ahead_by=0`; tip ancestor of main |
| `build/issue-33-release-readiness-ruff-fix` | `fc4b1d8628da859802f6e8b7776a2c0dfced9a20` | `ahead_by=0`; tip ancestor of main |
| `build/issue-33-release-readiness-verification` | `81209e455bbad9bd72d5bd7aecd31c8e55e3b764` | `ahead_by=0`; tip ancestor of main |
| `build/issue-33-v1-rc1` | `a751896e6e00c8244409f6ace3bc80353b6b4dca` | `ahead_by=0`; tip ancestor of main |
| `test/issue-30-synthetic-erp-acceptance-v2` | `34ef7a069d164cc47b40111689b59c69ac581832` | `ahead_by=0`; tip ancestor of main |

### Squash-merged candidates — exact head match to merged PR

| Branch | Tip SHA | Merged PR |
|---|---|---:|
| `build/issue-98-mcp-standalone-package` | `54852e44f334fe28e42ce2e7cf2a6b9e273b3d05` | [#100](https://github.com/mojtaba-arvin/prefetchguard/pull/100) |
| `chore/issue-55-python-formatting` | `9f3c6245978276ae50aa977ffd00381bfdc0ab1f` | [#56](https://github.com/mojtaba-arvin/prefetchguard/pull/56) |
| `chore/issue-55-python-formatting-v3` | `f2250fa977d2768e573ecc867a350b1f603d57bc` | [#60](https://github.com/mojtaba-arvin/prefetchguard/pull/60) |
| `ci/issue-90-commit-style-type` | `0a0e02aee129b942f6b43e09629185f18a40dc5d` | [#91](https://github.com/mojtaba-arvin/prefetchguard/pull/91) |
| `ci/issue-95-security-branch-prefix` | `239b6292bf8284e187fb5df6e162d5c410448118` | [#96](https://github.com/mojtaba-arvin/prefetchguard/pull/96) |
| `docs/issue-31-adoption-guides` | `476622a9015c4033e5a6dd8a8c8c4049d18a48a7` | [#97](https://github.com/mojtaba-arvin/prefetchguard/pull/97) |
| `feat/issue-12-python-sdk-v2` | `1555089b47c0380c674b1a66baa0c4a8bf5e4cba` | [#71](https://github.com/mojtaba-arvin/prefetchguard/pull/71) |
| `feat/issue-13-typescript-sdk-rebased` | `73876c89f38a19c544026b21289a6c05c24b5a32` | [#65](https://github.com/mojtaba-arvin/prefetchguard/pull/65) |
| `feat/issue-14-policy-evaluator-clean` | `d61e6fc71b7e8e3170fdc9f431f9b9c5026f49d3` | [#75](https://github.com/mojtaba-arvin/prefetchguard/pull/75) |
| `feat/issue-15-provenance-v2` | `616b004e7abcfa77fe3c735c88bbbe5dbc3a626a` | [#72](https://github.com/mojtaba-arvin/prefetchguard/pull/72) |
| `feat/issue-17-opentelemetry-exporter` | `ce2d10b3d11c5c96187f3cd71ff4e38d051e90d7` | [#69](https://github.com/mojtaba-arvin/prefetchguard/pull/69) |
| `feat/issue-18-langchain-adapter` | `b2b1fcdd86b0a7ad1579798d6c356a142b3745c9` | [#85](https://github.com/mojtaba-arvin/prefetchguard/pull/85) |
| `feat/issue-19-mcp-middleware` | `f7006d63cf559d67f710d118ecc5b37826ee1b70` | [#83](https://github.com/mojtaba-arvin/prefetchguard/pull/83) |
| `feat/issue-20-synthetic-erp-workload` | `86382c3b8d0d2d1964e6176e049206ab7e1516ea` | [#74](https://github.com/mojtaba-arvin/prefetchguard/pull/74) |
| `feat/issue-21-collector-api` | `b4c3d3ec99b453be2587acad01caefdf019d8e6f` | [#77](https://github.com/mojtaba-arvin/prefetchguard/pull/77) |
| `feat/issue-22-readonly-dashboard` | `2e501f2babc85a5f197e00d9d568a404b6571aee` | [#81](https://github.com/mojtaba-arvin/prefetchguard/pull/81) |
| `feat/issue-23-operational-metrics` | `afd628375aff871f1ca46892472d41fea42bde4e` | [#79](https://github.com/mojtaba-arvin/prefetchguard/pull/79) |
| `feat/issue-24-audit-export` | `063a90851f8d9b73f005a759ecf6497591fb931b` | [#87](https://github.com/mojtaba-arvin/prefetchguard/pull/87) |
| `feat/issue-25-policy-alerts` | `c6aaec78b180ffcca16312821daadf9fad3dc602` | [#88](https://github.com/mojtaba-arvin/prefetchguard/pull/88) |
| `feat/issue-26-comparative-evaluation` | `8d5c996de0ab7b5e2a1327d878fa6c977dcdb98c` | [#89](https://github.com/mojtaba-arvin/prefetchguard/pull/89) |
| `feat/issue-28-offline-deployment` | `16309dfdbacd3554957c286274f0a4314c813332` | [#93](https://github.com/mojtaba-arvin/prefetchguard/pull/93) |
| `fix/issue-50-privacy-test-lint` | `f13e4a5c11071f56c740afe6edaa882827d28d1e` | [#51](https://github.com/mojtaba-arvin/prefetchguard/pull/51) |
| `fix/issue-50-privacy-test-lint-v2` | `d99a56c4b5a5e5f56dea6a5a24016ca34f1a341c` | [#54](https://github.com/mojtaba-arvin/prefetchguard/pull/54) |
| `perf/issue-27-decision-overhead-benchmark` | `3292517b4833ee8caf31049228e31f6fdc486c9c` | [#92](https://github.com/mojtaba-arvin/prefetchguard/pull/92) |
| `security/issue-29-runtime-hardening` | `957f57f39ec8ba0e247d7e8f3b87ae6523d46e32` | [#94](https://github.com/mojtaba-arvin/prefetchguard/pull/94) |
| `test/issue-30-cross-language-acceptance` | `5050e1912ee4bcfa53bb7733a15eeff2778bf2e3` | [#99](https://github.com/mojtaba-arvin/prefetchguard/pull/99) |
| `test/issue-32-evidence-integrity` | `66165cca7bc7752623fce9cb077c9b9d97ae6e4a` | [#101](https://github.com/mojtaba-arvin/prefetchguard/pull/101) |

### Documentation branches consolidated in PR #174

| Branch | Tip SHA | Preserved file |
|---|---|---|
| `build/issue-33-release-v1.0.0` | `f257552698cf869e61403781dd68cea9198becdb` | `release/v1.0.0-ga-promotion.md` — content preserved in merged PR #174 |
| `build/issue-158-release-v1-0-0` | `342a41b0a62dee8d39e7009752add91d81d7cea9` | `release/issue-158-idempotency-dry-run.md` — content preserved in merged PR #174 |

### Current safe deletion commands

These 67 refs are safe to delete at the audit snapshot: 38 are ancestors of main, 27 exactly match merged PR heads, and 2 have their only content preserved in PR #174. Before executing, re-run the inventory and ensure each branch still points to the SHA recorded above. Do not delete the 19 legacy branches or main.

```sh
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-branch-workflow
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-clean-format
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-finalized
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-v1-rc1-final
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-v1-rc1-verified
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-149-stable-v1-0-0
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-154-release-branch-naming
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-158-idempotent-release-publish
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
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-32-evidence-artifact-and-corrections
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-102-benchmark-evidence-bundles
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/release/issue-149-stable-v1.0.0
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-30-synthetic-erp-acceptance-final
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-30-synthetic-erp-acceptance-rerun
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
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-98-mcp-standalone-package
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/chore/issue-55-python-formatting
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/chore/issue-55-python-formatting-v3
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/ci/issue-90-commit-style-type
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/ci/issue-95-security-branch-prefix
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-31-adoption-guides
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
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/fix/issue-50-privacy-test-lint
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/fix/issue-50-privacy-test-lint-v2
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/perf/issue-27-decision-overhead-benchmark
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/security/issue-29-runtime-hardening
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-30-cross-language-acceptance
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-32-evidence-integrity
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-v1.0.0
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-158-release-v1-0-0
```

### Issue-to-branch status mapping

- #109: no branch; parent external-pilot epic remains open.
- #130: `docs/issue-130-operator-agreement-template` — ancestor of main; merged preparation only; no operator opt-in recorded.
- #131: `docs/issue-131-pilot-environment-inventory` — ancestor of main; merged template only; no environment provisioned.
- #132: `docs/issue-132-pilot-workload-protocol` — ancestor of main; merged protocol; operator-specific values remain TBD.
- #133: `docs/issue-133-anythingllm-hook-assessment` and `docs/issue-133-prefetch-boundary-audit` — both ancestors of main; completed no-go for inspected AnythingLLM path.
- #134: `docs/issue-134-collector-deployment-runbook` — ancestor of main; runbook template only; no live collector deployment.
- #135: `docs/issue-135-pilot-safety-policy-template` — ancestor of main; default-deny template only; no operator-approved policy or runtime proof.
- #136–#141: no issue-specific branch currently exists; all remain open and downstream of operator admission/environment.
- #142: `docs/issue-142-branch-audit`, `docs/issue-142-branch-audit-refresh`, and `docs/issue-142-branch-audit-final` — all ancestors of main; latest authoritative report is this document.
- #162: `docs/issue-162-pilot-candidate-selection` — ancestor of main; technical prescreen complete, no operator admission.
- #164: `fix/issue-164-bound-telemetry-callbacks` — ancestor of main; implementation merged.
- #167: no current branch; implementation merged by PR #171.
- PR #173 merged the first corrective refresh; PR #174 consolidated the two standalone release notes. No open PRs remain.

### Decision

Keep #142 open until the 67 safe refs are actually deleted and deletion outcomes plus unchanged main/release tags are verified. Preserve the 19 legacy refs. The interim #173 count of 29 "unique" refs was a false positive caused by treating squash-merged commits as ancestry; this final audit uses exact merged-PR head SHA evidence instead.


### Post-merge branch deletion behavior correction — 2026-12-01

After PRs #173, #174, and #175 merged, fresh exact-name branch searches returned no matching head refs for those PR branches. Automatic deletion was therefore observed for those PR heads in this execution. The prior assertion that `delete_branch_on_merge=false` was in effect is withdrawn because current repository metadata does not expose that setting and observed behavior contradicts it. This does not imply the 67 historical candidate refs have been deleted; the fresh inventory still returns 87 refs. Recheck each target after any merge or deletion action.


## Live issue-branch refresh — 2026-12-01 11:00 local

A fresh comparison of each currently listed open-issue branch against main returned ahead_by=0 for all seven refs below. These branches contain no branch-only commits and are safe stale-ref cleanup candidates; this check does not revalidate the other 60 candidates in the broader 67-ref list.

| Open issue | Branch | Current comparison |
|---|---|---|
| #130 | docs/issue-130-operator-agreement-template | ahead_by=0 |
| #131 | docs/issue-131-pilot-environment-inventory | ahead_by=0 |
| #134 | docs/issue-134-collector-deployment-runbook | ahead_by=0 |
| #135 | docs/issue-135-pilot-safety-policy-template | ahead_by=0 |
| #142 | docs/issue-142-branch-audit | ahead_by=0 |
| #142 | docs/issue-142-branch-audit-final | ahead_by=0 |
| #142 | docs/issue-142-branch-audit-refresh | ahead_by=0 |

The current compare integration does not return the branch tip SHA and does not expose a ref-delete operation. Before deleting, rerun the comparison immediately and confirm ahead_by=0. Commands for these seven stale refs:

```sh
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-130-operator-agreement-template
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-131-pilot-environment-inventory
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-134-collector-deployment-runbook
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-135-pilot-safety-policy-template
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-142-branch-audit
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-142-branch-audit-final
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-142-branch-audit-refresh
```

No refs were deleted by this audit. Preserve main and all 19 legacy/unique-or-unproven refs. Keep #142 open until the complete candidate set is revalidated, actual deletions are recorded, and post-delete inventory plus release-tag integrity are checked.


## Exact branch-tip SHA verification — 2026-12-01 11:05 local

The Git refs API was queried for the current tip of each of the seven issue-linked stale refs. A second comparison against main at `33858d6333937721fa01dd5cd6a801cb525f906c` confirmed `ahead_by=0` for every branch. This supersedes the earlier note that the compare wrapper alone did not expose tip SHAs.

| Branch | Current tip SHA | Ahead by |
|---|---|---:|
| `docs/issue-130-operator-agreement-template` | `43def6ae31bc1841804b93f948da18817eecb311` | 0 |
| `docs/issue-131-pilot-environment-inventory` | `9d2be724cab6179e1be5b42f294f6b3316bdc8a0` | 0 |
| `docs/issue-134-collector-deployment-runbook` | `1953e1f00bacab3f52437384955f531be4fa5547` | 0 |
| `docs/issue-135-pilot-safety-policy-template` | `13512aa0a588b7dd9c47060fd6b564ce4fecb3c8` | 0 |
| `docs/issue-142-branch-audit` | `7f7d8292228396f156c0143c7918adfe87cb1aa8` | 0 |
| `docs/issue-142-branch-audit-final` | `1c4fbe8277603be986fdd3317fbc15442fc5e404` | 0 |
| `docs/issue-142-branch-audit-refresh` | `90c2f6de04e3c77a47f96bfbc09a9704f59d3f9a` | 0 |

These exact refs are stale and have no unique commits relative to main. Before deletion, re-read each ref and compare again; do not delete if its tip differs from the SHA above or if the comparison is no longer ahead_by=0. The GitHub connector still has no ref-delete action, so deletion is left to the documented operator commands. No refs were deleted by this verification.


## Authoritative live inventory — 2026-12-01 (after PR #180)

The Git refs endpoint returned exactly **80** branch refs, including protected `main`, at `main=e5b403769060fdcc83972ef997059df25e22a96c`. The 67 unique candidate branch names and tip SHAs in the final squash-aware audit were checked against this live inventory:

- **60 candidates remain present and all 60 current tip SHAs exactly match the audit SHA.** This includes the surviving members of the original 38 ancestry-safe, 27 squash-merged, and 2 content-consolidated categories; the seven absent refs are removed from those groups. The exact branch names are listed below.
- **7 candidate refs are already absent:** `docs/issue-130-operator-agreement-template`, `docs/issue-131-pilot-environment-inventory`, `docs/issue-134-collector-deployment-runbook`, `docs/issue-135-pilot-safety-policy-template`, `docs/issue-142-branch-audit`, `docs/issue-142-branch-audit-refresh`, and `docs/issue-142-branch-audit-final`.
- **19 legacy/unique-or-unproven branches remain** and are not deletion candidates.
- `main` remains present and protected. Inventory arithmetic: 60 safe candidates + 19 preserved branches + main = 80.
- All 60 present candidate refs match their recorded SHA exactly; none has moved. The ancestry and merged-PR/content-equivalence proof remains as described in the classification above.
- Stable tag `v1.0.0` remains at `5b4908b2ed336e00da29414ad7dabf60a3bec594`; `v1.0.0-rc.1` remains at `174d09ef4743829ae35726f61771b352d775363c`.

### Remaining 60 exact deletion commands

The following 60 refs are the only remaining deletion candidates from this audit. They are SHA-verified at this inventory snapshot. Re-run the matching-refs inventory and compare each target's tip with the audit immediately before deletion. Do not delete any branch not listed here; preserve all 19 legacy branches and `main`.

```sh
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-branch-workflow
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-clean-format
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-finalized
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-v1-rc1-final
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-v1-rc1-verified
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-149-stable-v1-0-0
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-154-release-branch-naming
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-158-idempotent-release-publish
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-31-operator-troubleshooting-v2
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-132-pilot-workload-protocol
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-133-anythingllm-hook-assessment
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-133-prefetch-boundary-audit
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-149-ga-release-record
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-162-pilot-candidate-selection
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/fix/issue-164-bound-telemetry-callbacks
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-32-evidence-artifact-and-corrections
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-102-benchmark-evidence-bundles
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/release/issue-149-stable-v1.0.0
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-30-synthetic-erp-acceptance-final
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-30-synthetic-erp-acceptance-rerun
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
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-98-mcp-standalone-package
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/chore/issue-55-python-formatting
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/chore/issue-55-python-formatting-v3
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/ci/issue-90-commit-style-type
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/ci/issue-95-security-branch-prefix
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-31-adoption-guides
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
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/fix/issue-50-privacy-test-lint
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/fix/issue-50-privacy-test-lint-v2
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/perf/issue-27-decision-overhead-benchmark
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/security/issue-29-runtime-hardening
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-30-cross-language-acceptance
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-32-evidence-integrity
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-v1.0.0
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-158-release-v1-0-0
```

No branch deletion was executed by this assistant because the connected GitHub action set exposes branch creation and update but not a delete-ref operation. #142 remains open until the 60 refs are deleted by an authorized GitHub identity and a post-delete inventory confirms exactly 19 preserved branches plus protected main, with both release tags unchanged.


## Live inventory refresh — 2026-12-01 12:16 local

A fresh Git refs API inventory after PR #182 and while PR #183 is open returned **81 branch refs**:

- The 60 cleanup-candidate refs listed in the authoritative post-PR-181 inventory are the candidate set to revalidate before deletion. Seven refs from the older inventory remain absent: `docs/issue-130-operator-agreement-template`, `docs/issue-131-pilot-environment-inventory`, `docs/issue-134-collector-deployment-runbook`, `docs/issue-135-pilot-safety-policy-template`, `docs/issue-142-branch-audit`, `docs/issue-142-branch-audit-refresh`, and `docs/issue-142-branch-audit-final`.
- The 19 preserved legacy/unique-or-unproven refs and protected `main` remain in the inventory.
- One additional active task ref is present: `test/issue-177-guarded-retriever-conformance` at `67d256a6fb64912da6dabdbabebb1986f96b4abd`, associated with open PR #183. It is not a cleanup candidate.
- `main` remains at `921cb650a3cd55c4e3887ea90560a64371e65640`.
- Stable tags remain `v1.0.0=5b4908b2ed336e00da29414ad7dabf60a3bec594` and `v1.0.0-rc.1=174d09ef4743829ae35726f61771b352d775363c`.

Inventory arithmetic at this snapshot: 60 candidate refs (subject to immediate pre-delete SHA revalidation) + 19 preserved legacy refs + protected main + 1 active PR branch = 81. This refresh does **not** assert that the 60 candidate tips were revalidated against their recorded SHAs in this pass, and no refs were deleted. Keep #142 open until an authorized identity deletes only the revalidated candidates and a post-delete inventory confirms the preserved refs and tags.


## Post-merge live inventory — 2026-12-01 12:18 local

After PR #183 and PR #184 merged, a fresh Git refs inventory returned **80 refs**:

- All 60 still-present cleanup-candidate branch names from the authoritative list are present.
- The same seven historical candidate refs remain absent: `docs/issue-130-operator-agreement-template`, `docs/issue-131-pilot-environment-inventory`, `docs/issue-134-collector-deployment-runbook`, `docs/issue-135-pilot-safety-policy-template`, `docs/issue-142-branch-audit`, `docs/issue-142-branch-audit-refresh`, and `docs/issue-142-branch-audit-final`.
- The 19 preserved legacy/unique-or-unproven refs and protected `main` remain.
- The active task branches for PR #183 and PR #184 are no longer present after their merges. Their merged work is in main.
- `main` is now `c7b2f9941465ab065cdda3df80274697a8aa3151`.
- Release tags remain unchanged: `v1.0.0=5b4908b2ed336e00da29414ad7dabf60a3bec594`, `v1.0.0-rc.1=174d09ef4743829ae35726f61771b352d775363c`.

Arithmetic: 60 candidate refs + 19 preserved legacy refs + main = 80. This pass confirms names/presence, not current-tip equality to every recorded candidate SHA. Re-read and compare each candidate tip immediately before deletion. No refs were deleted by this execution. #142 remains open pending authorized deletion and post-delete inventory/tag verification.


## Exact SHA revalidation — 2026-12-01 12:20 local

A fresh Git refs inventory was compared against every branch-tip SHA recorded in the ancestry-safe, squash-merged, and content-consolidated candidate tables above:

- 67 candidate names in the historical audit.
- 60 are currently present; **all 60 current tip SHAs exactly match** their recorded audit SHAs.
- The other seven candidate refs remain absent.
- No candidate has moved since its recorded safe classification.
- Current inventory remains 80 refs: 60 candidates + 19 preserved legacy refs + protected main.
- Main remains `c7b2f9941465ab065cdda3df80274697a8aa3151`; stable and RC tags remain unchanged.

The 60 listed candidate refs are therefore verified cleanup targets at this snapshot. Delete only those 60 names, and re-read their tips immediately before deletion if any time has elapsed. Preserve all 19 legacy refs and `main`. This assistant did not delete any refs because no ref-delete action is exposed by the connected GitHub integration. Keep #142 open until an authorized identity performs the deletions and post-delete inventory/tag verification succeeds.
