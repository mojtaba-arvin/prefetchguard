# Branch cleanup audit — canonical post-merge snapshot

**Issue:** [#142](https://github.com/mojtaba-arvin/prefetchguard/issues/142)  
**Snapshot:** 2026-12-01 13:38 (UTC+04:00)  
**Default branch:** `main` at `7caba373bed2db7180236ce43a2b55c6637bc7cd`  
**Manifest:** [branch-cleanup-manifest-2026-12-01.json](branch-cleanup-manifest-2026-12-01.json)

## Authoritative inventory

A fresh Git refs inventory was reconciled against the final squash-aware proof table and the post-merge branch refs.

| Classification | Count | Action |
|---|---:|---|
| Proven cleanup candidates currently present | 60 | Eligible for deletion after immediate SHA revalidation |
| Superseded temporary branch from closed PR #186 | 1 | Eligible for deletion; tree identical to merged PR #187 |
| Previously audited candidates already absent | 7 | No action |
| Legacy / unique / unproven branches | 19 | Preserve |
| Protected default branch | 1 | Preserve |
| **Total refs** | **81** | |

The original 67 audited candidates consist of 38 ancestry-proven branches, 27 branches whose exact tips match merged PR heads, and 2 documentation branches whose only content was preserved in merged PR #174. Seven of the 67 are already absent. All 60 currently present original candidates match their recorded SHA exactly; there are zero mismatches.

The extra temporary branch `audit/issue-142-canonical-manifest` belongs to closed, unmerged PR #186. Its tip commit `836a7a515de0d0c046096f56c345e9bd28ec352c` has the same Git tree `e0f88b346cff6ed1efa5eae80ef3056fcb3821ac` as merged PR #187's head `2b5e74e85ed2b7cd9551e865dffd9312639a1b9c`. It contains no unique file state and is not one of the 19 preserved branches.

## Current deletion candidates — exact SHA and proof

| Branch | Current tip SHA | Proof class |
|---|---|---|
| `build/issue-149-stable-v1-0-0` | `2277cfe173f8508dae010d4a0e6beecc63b7df3c` | ancestry |
| `build/issue-154-release-branch-naming` | `a974de117762ae636ce119cd1d6e119472e8f041` | ancestry |
| `build/issue-158-idempotent-release-publish` | `129149055a0202ec7dbf651e88c8291b905778bf` | ancestry |
| `build/issue-158-release-v1-0-0` | `342a41b0a62dee8d39e7009752add91d81d7cea9` | content-preserved |
| `build/issue-33-release-branch-workflow` | `a72f77ff8f86793c788de64067c3cbf3dc6c4239` | ancestry |
| `build/issue-33-release-readiness` | `7bc051ad2d42c52f4b9f0b8f4bc65d945b4b0820` | ancestry |
| `build/issue-33-release-readiness-clean-format` | `f761808d016bacdae7159a6f9b75a4787f31bf89` | ancestry |
| `build/issue-33-release-readiness-final-checks` | `2270dc1cae2ab045c1f83a41ea1470fd3175a9f2` | ancestry |
| `build/issue-33-release-readiness-final-ci` | `51ce27e2ffe26be418e168099e79b901db3255ab` | ancestry |
| `build/issue-33-release-readiness-final-import-fix` | `2d6f54ba2bb7d8405cee9b27a7cee4b89537f5b6` | ancestry |
| `build/issue-33-release-readiness-final-lint` | `72680a3dd16e705460709ccfe99f72e57bfa3526` | ancestry |
| `build/issue-33-release-readiness-final-lint-py310` | `602643b2a9a023d09855084845a3ef0b645e5ac5` | ancestry |
| `build/issue-33-release-readiness-finalized` | `f761808d016bacdae7159a6f9b75a4787f31bf89` | ancestry |
| `build/issue-33-release-readiness-release-gate` | `532ca40a62b99406b39fcc3314116ddafa91c9d7` | ancestry |
| `build/issue-33-release-readiness-ruff-fix` | `fc4b1d8628da859802f6e8b7776a2c0dfced9a20` | ancestry |
| `build/issue-33-release-readiness-verification` | `81209e455bbad9bd72d5bd7aecd31c8e55e3b764` | ancestry |
| `build/issue-33-release-v1.0.0` | `f257552698cf869e61403781dd68cea9198becdb` | content-preserved |
| `build/issue-33-v1-rc1` | `a751896e6e00c8244409f6ace3bc80353b6b4dca` | ancestry |
| `build/issue-33-v1-rc1-final` | `cf465786dc96c86140bb71ba6d47da10162a8320` | ancestry |
| `build/issue-33-v1-rc1-verified` | `cf465786dc96c86140bb71ba6d47da10162a8320` | ancestry |
| `build/issue-98-mcp-standalone-package` | `54852e44f334fe28e42ce2e7cf2a6b9e273b3d05` | merged-pr-head |
| `chore/issue-55-python-formatting` | `9f3c6245978276ae50aa977ffd00381bfdc0ab1f` | merged-pr-head |
| `chore/issue-55-python-formatting-v3` | `f2250fa977d2768e573ecc867a350b1f603d57bc` | merged-pr-head |
| `ci/issue-90-commit-style-type` | `0a0e02aee129b942f6b43e09629185f18a40dc5d` | merged-pr-head |
| `ci/issue-95-security-branch-prefix` | `239b6292bf8284e187fb5df6e162d5c410448118` | merged-pr-head |
| `docs/issue-132-pilot-workload-protocol` | `92e7f2d8d4347304fdf5ea95a5ea66adba6b8dfa` | ancestry |
| `docs/issue-133-anythingllm-hook-assessment` | `c4ad612a6b932005d00de3256bfc16ee85778c20` | ancestry |
| `docs/issue-133-prefetch-boundary-audit` | `a8fd6edc6e569d55f74503cbef53d971ff9b21aa` | ancestry |
| `docs/issue-149-ga-release-record` | `acb778e8106aa8df34a4528b6279d603ff864ae3` | ancestry |
| `docs/issue-162-pilot-candidate-selection` | `7c0d1ebcca5f5acd65867d3e3b9c95b89bf5c25d` | ancestry |
| `docs/issue-31-adoption-guides` | `476622a9015c4033e5a6dd8a8c8c4049d18a48a7` | merged-pr-head |
| `docs/issue-31-operator-troubleshooting-v2` | `0d388f5344dd4985700e15cdeb1edf592606a115` | ancestry |
| `feat/issue-102-benchmark-evidence-bundles` | `f9b2477ce1552a4f6f57672fee11bf679d4dd871` | ancestry |
| `feat/issue-12-python-sdk-v2` | `1555089b47c0380c674b1a66baa0c4a8bf5e4cba` | merged-pr-head |
| `feat/issue-13-typescript-sdk-rebased` | `73876c89f38a19c544026b21289a6c05c24b5a32` | merged-pr-head |
| `feat/issue-14-policy-evaluator-clean` | `d61e6fc71b7e8e3170fdc9f431f9b9c5026f49d3` | merged-pr-head |
| `feat/issue-15-provenance-v2` | `616b004e7abcfa77fe3c735c88bbbe5dbc3a626a` | merged-pr-head |
| `feat/issue-17-opentelemetry-exporter` | `ce2d10b3d11c5c96187f3cd71ff4e38d051e90d7` | merged-pr-head |
| `feat/issue-18-langchain-adapter` | `b2b1fcdd86b0a7ad1579798d6c356a142b3745c9` | merged-pr-head |
| `feat/issue-19-mcp-middleware` | `f7006d63cf559d67f710d118ecc5b37826ee1b70` | merged-pr-head |
| `feat/issue-20-synthetic-erp-workload` | `86382c3b8d0d2d1964e6176e049206ab7e1516ea` | merged-pr-head |
| `feat/issue-21-collector-api` | `b4c3d3ec99b453be2587acad01caefdf019d8e6f` | merged-pr-head |
| `feat/issue-22-readonly-dashboard` | `2e501f2babc85a5f197e00d9d568a404b6571aee` | merged-pr-head |
| `feat/issue-23-operational-metrics` | `afd628375aff871f1ca46892472d41fea42bde4e` | merged-pr-head |
| `feat/issue-24-audit-export` | `063a90851f8d9b73f005a759ecf6497591fb931b` | merged-pr-head |
| `feat/issue-25-policy-alerts` | `c6aaec78b180ffcca16312821daadf9fad3dc602` | merged-pr-head |
| `feat/issue-26-comparative-evaluation` | `8d5c996de0ab7b5e2a1327d878fa6c977dcdb98c` | merged-pr-head |
| `feat/issue-28-offline-deployment` | `16309dfdbacd3554957c286274f0a4314c813332` | merged-pr-head |
| `feat/issue-32-evidence-artifact-and-corrections` | `3c955ead256c8780d2d69fd8fce1e1f5b8a45d8c` | ancestry |
| `fix/issue-164-bound-telemetry-callbacks` | `ecc0dd30eab92c597cd9933c80fd094de2f72673` | ancestry |
| `fix/issue-50-privacy-test-lint` | `f13e4a5c11071f56c740afe6edaa882827d28d1e` | merged-pr-head |
| `fix/issue-50-privacy-test-lint-v2` | `d99a56c4b5a5e5f56dea6a5a24016ca34f1a341c` | merged-pr-head |
| `perf/issue-27-decision-overhead-benchmark` | `3292517b4833ee8caf31049228e31f6fdc486c9c` | merged-pr-head |
| `release/issue-149-stable-v1.0.0` | `2277cfe173f8508dae010d4a0e6beecc63b7df3c` | ancestry |
| `security/issue-29-runtime-hardening` | `957f57f39ec8ba0e247d7e8f3b87ae6523d46e32` | merged-pr-head |
| `test/issue-30-cross-language-acceptance` | `5050e1912ee4bcfa53bb7733a15eeff2778bf2e3` | merged-pr-head |
| `test/issue-30-synthetic-erp-acceptance-final` | `e72edf541e7c1c72e11226c7458e80750b1ca0c2` | ancestry |
| `test/issue-30-synthetic-erp-acceptance-rerun` | `e72edf541e7c1c72e11226c7458e80750b1ca0c2` | ancestry |
| `test/issue-30-synthetic-erp-acceptance-v2` | `34ef7a069d164cc47b40111689b59c69ac581832` | ancestry |
| `test/issue-32-evidence-integrity` | `66165cca7bc7752623fce9cb077c9b9d97ae6e4a` | merged-pr-head |

## Superseded temporary branch

| Branch | Current tip SHA | Proof |
|---|---|---|
| `audit/issue-142-canonical-manifest` | `836a7a515de0d0c046096f56c345e9bd28ec352c` | Tree identical to merged PR #187 head |

## Previously absent candidates

- `docs/issue-130-operator-agreement-template` — recorded SHA `43def6ae31bc1841804b93f948da18817eecb311`; ref is already absent
- `docs/issue-131-pilot-environment-inventory` — recorded SHA `9d2be724cab6179e1be5b42f294f6b3316bdc8a0`; ref is already absent
- `docs/issue-134-collector-deployment-runbook` — recorded SHA `1953e1f00bacab3f52437384955f531be4fa5547`; ref is already absent
- `docs/issue-135-pilot-safety-policy-template` — recorded SHA `13512aa0a588b7dd9c47060fd6b564ce4fecb3c8`; ref is already absent
- `docs/issue-142-branch-audit` — recorded SHA `7f7d8292228396f156c0143c7918adfe87cb1aa8`; ref is already absent
- `docs/issue-142-branch-audit-final` — recorded SHA `1c4fbe8277603be986fdd3317fbc15442fc5e404`; ref is already absent
- `docs/issue-142-branch-audit-refresh` — recorded SHA `90c2f6de04e3c77a47f96bfbc09a9704f59d3f9a`; ref is already absent

## Preserved branches — do not delete

- `build/issue-11-monorepo-bootstrap`
- `build/issue-11-monorepo-bootstrap-v2`
- `build/issue-11-monorepo-bootstrap-v3`
- `build/issue-33-release-readiness-final`
- `build/issue-33-release-v1.0.0-rc.1`
- `docs/issue-31-operator-troubleshooting`
- `docs/issue-6-architecture-rfc`
- `docs/issue-7-threat-model-privacy`
- `feat/issue-12-python-sdk`
- `feat/issue-12-python-sdk-clean`
- `feat/issue-12-python-sdk-ready`
- `feat/issue-12-python-sdk-rebased`
- `feat/issue-13-typescript-sdk`
- `feat/issue-14-deterministic-policy-evaluator`
- `feat/issue-14-deterministic-policy-evaluator-rebased`
- `feat/issue-14-policy-evaluator-v2`
- `feat/issue-15-provenance-builder-validator`
- `feat/issue-8-decision-schema`
- `test/issue-30-synthetic-erp-adapter-flow`

## Release integrity

- `v1.0.0`: `5b4908b2ed336e00da29414ad7dabf60a3bec594`
- `v1.0.0-rc.1`: `174d09ef4743829ae35726f61771b352d775363c`
- `main` is protected and remains at `7caba373bed2db7180236ce43a2b55c6637bc7cd`.

## Deletion procedure

No branch refs were deleted by this audit. Before executing the commands below, re-read each of the 60 candidate refs and the superseded temporary ref, and compare their live tips with the manifest SHA. Stop if any ref has moved. Delete only these 61 refs; never delete `main`, the 19 preserved branches, or an unlisted ref.

The GitHub ref-delete API does not provide an atomic compare-and-delete by SHA, so there is a small race between the final SHA read and deletion. The list is safe at this snapshot; repeat the SHA check immediately before each deletion.

```sh
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-149-stable-v1-0-0
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-154-release-branch-naming
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-158-idempotent-release-publish
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-158-release-v1-0-0
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-branch-workflow
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-clean-format
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-final-checks
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-final-ci
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-final-import-fix
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-final-lint
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-final-lint-py310
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-finalized
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-release-gate
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-ruff-fix
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-readiness-verification
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-release-v1.0.0
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-v1-rc1
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-v1-rc1-final
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-33-v1-rc1-verified
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/build/issue-98-mcp-standalone-package
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/chore/issue-55-python-formatting
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/chore/issue-55-python-formatting-v3
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/ci/issue-90-commit-style-type
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/ci/issue-95-security-branch-prefix
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-132-pilot-workload-protocol
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-133-anythingllm-hook-assessment
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-133-prefetch-boundary-audit
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-149-ga-release-record
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-162-pilot-candidate-selection
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-31-adoption-guides
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/docs/issue-31-operator-troubleshooting-v2
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/feat/issue-102-benchmark-evidence-bundles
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
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/fix/issue-164-bound-telemetry-callbacks
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/fix/issue-50-privacy-test-lint
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/fix/issue-50-privacy-test-lint-v2
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/perf/issue-27-decision-overhead-benchmark
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/release/issue-149-stable-v1.0.0
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/security/issue-29-runtime-hardening
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-30-cross-language-acceptance
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-30-synthetic-erp-acceptance-final
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-30-synthetic-erp-acceptance-rerun
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-30-synthetic-erp-acceptance-v2
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/test/issue-32-evidence-integrity
gh api -X DELETE repos/mojtaba-arvin/prefetchguard/git/refs/heads/audit/issue-142-canonical-manifest
```

## Post-delete acceptance

1. Re-query all branch refs; expected inventory after deleting these 61 refs: 20 refs (19 preserved + `main`).
2. Confirm every preserved branch still exists; if any has advanced since this snapshot, preserve its new tip.
3. Confirm `main` and both release tag SHAs are unchanged.
4. Record actual deletion results and post-delete inventory here, then close #142.

## Scope and caveats

- This is repository maintenance only; it does not establish pilot readiness.
- The active pilot issues #109, #130, #131, #134–#141, and #177 have no active implementation branches in the current inventory.
- #130 remains blocked on written opt-in from an independent operator. Repository-owner permission to modify this repository is not operator consent.
- No live host was accessed, provisioned, contacted, or instrumented.
