# Branch cleanup audit — canonical post-merge snapshot

**Issue:** [#142](https://github.com/mojtaba-arvin/prefetchguard/issues/142)  
**Snapshot:** 2026-12-01 22:56 (UTC+04:00)  
**Default branch:** `main` at `6cf84619eaf0f836d574ab102e420e3edfd42e06`  
**Manifest:** [branch-cleanup-manifest-2026-12-01.json](branch-cleanup-manifest-2026-12-01.json)

## Authoritative inventory

A fresh Git refs inventory was reconciled against the final squash-aware proof table and the post-merge branch refs.

| Classification | Count | Action |
|---|---:|---|
| Proven cleanup candidates currently present | 60 | Eligible for deletion after immediate SHA revalidation |
| Superseded temporary branches from closed/superseded work | 5 | Eligible for deletion after exact SHA revalidation |
| Previously audited candidates already absent | 7 | No action |
| Legacy / unique / unproven branches | 19 | Preserve |
| Protected default branch | 1 | Preserve |
| **Total refs** | **85** | |

The original 67 audited candidates consist of 38 ancestry-proven branches, 27 branches whose exact tips match merged PR heads, and 2 documentation branches whose only content was preserved in merged PR #174. Seven of the 67 are already absent. All 60 currently present original candidates match their recorded SHA exactly; there are zero mismatches.

The five superseded temporary refs are not part of the 19 preserved branches: (1) `audit/issue-142-canonical-manifest` from closed PR #186 has the same Git tree `e0f88b346cff6ed1efa5eae80ef3056fcb3821ac` as merged PR #187; (2) `feat/issue-199-tenant-archive-export` from closed PR #204 is superseded by merged PR #206 and tombstone PR #212 — all 7 archive tests, all 38 old auth/storage symbols, and all 13 old README headings are present on main; (3) `ci/issue-211-recovery-drill-workflow` is behind main with zero commits ahead, and the workflow file is present on main; (4) `docs/issue-142-final-branch-preflight` from closed PR #231 is superseded by merged PR #234; (5) `docs/issue-241-ha-storage-architecture` from closed PR #242 is superseded by merged PR #244, and both affected file blob SHAs match main exactly. All five live tips were re-read and matched exactly.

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

## Superseded temporary branches

| Branch | Current tip SHA | Proof |
|---|---|---|
| `audit/issue-142-canonical-manifest` | `836a7a515de0d0c046096f56c345e9bd28ec352c` | Tree identical to merged PR #187 head |
| `feat/issue-199-tenant-archive-export` | `1cc30273a9478293cf9ec5bd5d6664b298f8d012` | PR #204 closed/superseded by merged #206; archive methods/tests/docs preserved on main and extended by #212 |
| `ci/issue-211-recovery-drill-workflow` | `2ec633560a5b040e2fb6ee3742feb1b42244e8a3` | Zero commits ahead of main; workflow file committed on main |
| `docs/issue-241-ha-storage-architecture` | `6e8b542ea054c72b60001b11018fd3f4f8011122` | Closed PR #242 superseded by merged PR #244; both changed file blob SHAs are identical to main |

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
- `main` is protected and was at `3b2f8de0e5927500faffb3416b120f17e2c33f71` at this inventory snapshot.

## Deletion procedure

No branch refs were deleted by this audit. The refreshed manifest contains 60 original proven candidates plus 5 superseded temporary refs: 65 deletion targets. It preserves 19 legacy branches and protected main. Re-run the exact inventory/SHA preflight immediately before deletion; stop on any difference.

Run from a checkout containing the refreshed manifest with authenticated gh and jq. The preflight compares the complete live branch-name set, all candidate and superseded SHA values, and release tags before deleting anything. The deletion loop rechecks each target SHA immediately before its DELETE call. GitHub does not provide atomic compare-and-delete, so the loop minimizes but cannot eliminate the race between the final read and ref deletion.

Run from the repository root with authenticated `gh` and `jq`:

~~~bash
bash scripts/ops/cleanup-stale-branches.sh
~~~

The committed script refuses to run while any PR is open; compares the complete live branch-name set with the manifest; verifies all 65 target SHAs and both release tags; requires the operator to type `DELETE`; rechecks each target SHA immediately before its DELETE call; and verifies exactly 20 remaining refs (19 preserved + `main`) with main and release tags unchanged. GitHub does not provide atomic compare-and-delete, so the script minimizes but cannot eliminate the race between the final read and ref deletion.

## Post-delete acceptance

1. Re-query all branch refs; expected inventory after deleting these 63 refs: 20 refs (19 preserved + `main`).
2. Confirm every preserved branch still exists; if any has advanced since this snapshot, preserve its new tip.
3. Confirm `main` and both release tag SHAs are unchanged.
4. Record actual deletion results and post-delete inventory here, then close #142.

## Scope and caveats

- This is repository maintenance only; it does not establish pilot readiness.
- The active pilot issues #109, #130, #131, #134–#141, and #193 have no active implementation branches in the current inventory.
- #130 remains blocked on written opt-in from an independent operator. Repository-owner permission to modify this repository is not operator consent.
- No live host was accessed, provisioned, contacted, or instrumented.


## Final live preflight refresh — 2026-12-01 21:48 UTC+04:00

- Main at preflight: `e1f010cc2f3ee66f18d9bc237f7afe7b3cdde03f`.
- Live branch refs: 84 including the closed PR #231 branch. Excluding the temporary `docs/issue-142-final-branch-preflight` branch, the complete manifest branch-name set matched exactly: 60 present cleanup candidates + 3 superseded temporary refs + 19 preserved legacy refs + protected `main`.
- All 63 present deletion targets matched their manifest `expectedSha` values exactly. Zero missing refs, zero mismatches, zero unexpected refs; all 19 preserve refs were present. The seven `alreadyAbsent` entries remained absent.
- Release tags remained unchanged: `v1.0.0=5b4908b2ed336e00da29414ad7dabf60a3bec594`; `v1.0.0-rc.1=174d09ef4743829ae35726f61771b352d775363c`.
- No branch refs have been deleted. The guarded cleanup procedure remains owner-executed because this connected GitHub interface has no ref-delete action.
- Historical note: the closed PR #231 branch `docs/issue-142-final-branch-preflight` was outside the 21:48 manifest snapshot. It is now explicitly included as the fourth superseded temporary ref in the 21:50 replacement manifest. The current temporary branch `docs/issue-142-final-preflight-v2` remains outside the manifest until its PR merges.

Expected post-cleanup inventory remains exactly 20 refs: 19 preserved branches plus `main`. Do not close #142 until the owner-run deletion and all postconditions are confirmed.


## Replacement audit snapshot — 2026-12-01 21:50 UTC+04:00

- Main at snapshot: `e1f010cc2f3ee66f18d9bc237f7afe7b3cdde03f`.
- The 84-ref manifest inventory comprises 60 present cleanup candidates, 4 superseded temporary branches, 19 preserved legacy refs, and protected `main`. The newly created PR #234 branch is the only extra live ref during this review and is intentionally not part of the snapshot.
- All 64 present deletion targets match their expected SHAs exactly; zero mismatches, zero missing manifest refs, zero unexpected refs after excluding the current PR branch; all 19 preserve refs are present. The seven previously absent refs remain absent.
- Release tags remain unchanged: `v1.0.0=5b4908b2ed336e00da29414ad7dabf60a3bec594`; `v1.0.0-rc.1=174d09ef4743829ae35726f61771b352d775363c`.
- No branch refs have been deleted. The guarded owner-run command in this document is the remaining operation; re-run the full preflight after PR #234 merges before executing it.

Expected post-cleanup inventory: exactly 20 refs (19 preserved branches + `main`). Keep #142 open until the owner-run deletion and all postconditions are confirmed.


## Post-merge live revalidation — 2026-12-01 21:52 UTC+04:00

- PR [#234](https://github.com/mojtaba-arvin/prefetchguard/pull/234) merged as `8d4e0bb2acc220f631347c7e678991a761c44fb8`; its temporary branch was automatically removed.
- Current main at revalidation: `8d4e0bb2acc220f631347c7e678991a761c44fb8`.
- Live branch refs: 84. The complete manifest branch-name set matched exactly: 60 present cleanup candidates + 4 superseded temporary refs + 19 preserved legacy refs + protected `main`.
- All 64 present deletion targets matched their expected SHAs exactly. Zero missing refs, zero mismatches, zero unexpected refs; all 19 preserve refs were present. The seven `alreadyAbsent` entries remained absent.
- Release tags remained unchanged: `v1.0.0=5b4908b2ed336e00da29414ad7dabf60a3bec594`; `v1.0.0-rc.1=174d09ef4743829ae35726f61771b352d775363c`.
- No branch refs have been deleted. The only remaining operation is the owner-run guarded cleanup command above. It rechecks each target SHA immediately before deletion, verifies the full remaining branch set is exactly 19 preserved refs + `main`, and confirms main and both release tags did not move during deletion.

This audit PR branch is temporary and intentionally not part of the manifest. Re-run the complete preflight after this PR merges and its branch is removed. Keep #142 open until the owner-run deletion and all postconditions are confirmed.


## Live inventory revalidation — 2026-12-01 22:28 UTC+04:00

- Main at revalidation: `49758245a82f4007de310ffc7ecf5b94456ab013` (after merged PR #236).
- Live branch inventory: 84 refs. The complete branch-name set exactly matches this manifest: 60 present cleanup candidates + 4 superseded temporary refs + 19 preserved legacy refs + protected `main`.
- Revalidated all 64 present deletion targets against their manifest `expectedSha`: 64/64 exact matches, zero mismatches. All 19 preserve-list refs are present; zero unexpected or missing refs.
- The seven `alreadyAbsent` candidates remain absent.
- Release tags are unchanged: `v1.0.0=5b4908b2ed336e00da29414ad7dabf60a3bec594`; `v1.0.0-rc.1=174d09ef4743829ae35726f61771b352d775363c`.
- No branch refs were deleted. The connected GitHub integration still exposes no ref-delete action. The owner-run guarded command remains the final action; it must be executed only against a fresh inventory and must verify exactly 19 preserved refs + `main`, with main and both tags unchanged.

Expected post-cleanup inventory: exactly 20 refs. Keep #142 open until the guarded deletion and postconditions are actually executed and confirmed.


## Final live inventory revalidation — 2026-12-01 22:48 UTC+04:00

- Main at manifest snapshot: `aa493b7f3c2abb231115f09cbf29e50519d49a50` (after merged PR #246).
- Live branch refs: 85. The 84 refs in the prior manifest plus the single superseded branch `docs/issue-241-ha-storage-architecture` are now classified; no active PR branches remain.
- The inventory reconciles to 60 present original cleanup candidates + 5 superseded temporary refs + 19 preserved legacy refs + protected `main` = 85 refs. Seven previously absent candidates remain absent.
- All 65 present deletion targets match their expected SHAs exactly. All 19 preserve refs are present. Zero missing refs, zero unexpected refs, zero SHA mismatches.
- The new superseded #242 branch is content-preserved by merged PR #244: ADR-010 blob `b11443d02a6bebac868ea48425760743d94062fb` and architecture decision index blob `f7dd198b5935af8eab6f7736917ee35d8c373cf3` are byte-identical to main.
- Release tags remain unchanged: `v1.0.0=5b4908b2ed336e00da29414ad7dabf60a3bec594`; `v1.0.0-rc.1=174d09ef4743829ae35726f61771b352d775363c`.
- No branch refs have been deleted. The guarded owner-run command now targets 65 proven refs and verifies the exact 20-ref postcondition (19 preserve refs + `main`). Re-run it only after confirming the inventory and tag SHAs remain unchanged immediately before execution.

#142 remains open until the owner runs the guarded cleanup and confirms all postconditions. This connected GitHub integration has no branch-ref deletion action, so deletion has not been claimed.


## Post-merge revalidation after slow-I/O hardening — 2026-12-01 22:56 UTC+04:00

- PR #248 merged as `54a4c8f69f3d774bf062890b4e07eb989e033ac5` and PR #249 merged as `6cf84619eaf0f836d574ab102e420e3edfd42e06`; both temporary branches were automatically deleted.
- Current main: `6cf84619eaf0f836d574ab102e420e3edfd42e06`.
- Live branch refs: 85, exactly matching the refreshed manifest's 85 refs (60 original cleanup candidates + 5 superseded temporary refs + 19 preserved legacy refs + protected main).
- All 65 present deletion targets match expected SHAs; all 19 preserve refs exist; zero missing refs, zero unexpected refs, zero mismatches. Seven previously absent candidates remain absent.
- Release tags are unchanged: `v1.0.0=5b4908b2ed336e00da29414ad7dabf60a3bec594`; `v1.0.0-rc.1=174d09ef4743829ae35726f61771b352d775363c`.
- There are no open pull requests. No branch refs have been deleted. The guarded command above is ready for owner execution and will verify the inventory again immediately before deletion.

Expected post-cleanup inventory: exactly 20 refs (19 preserved branches + main). Keep #142 open until the owner runs the command and confirms every deletion and postcondition. The connected GitHub integration has no branch-ref deletion action.


## Full live inventory refresh — 2026-12-02 11:38 UTC+04:00

- Main at capture: `b5e552a003e91e5a178b1aba2610fad1a64d6b7f`.
- Live branch inventory: 91 refs, exactly matching 60 cleanup candidates + 11 superseded temporary refs + 19 preserved legacy refs + protected `main`.
- All 71 present deletion targets (60 candidates + 11 superseded) match their recorded expected SHAs. All 19 preserve refs are present. All 7 previously absent candidates remain absent. No missing or unclassified branch refs remain.
- Release tags are unchanged: `v1.0.0=5b4908b2ed336e00da29414ad7dabf60a3bec594`; `v1.0.0-rc.1=174d09ef4743829ae35726f61771b352d775363c`.
- Added six exact-SHA superseded refs after content/ancestry review: the behind-only #211 report branch; closed #240/#256 implementation branches whose behavior is present in main; and closed replacement branches for PRs #269/#270/#274 whose final content is merged by PRs #271/#273/#275.
- No branch refs have been deleted. The guarded owner-run command below this audit remains the only deletion path. It checks the full branch set, preflights all target SHAs and release tags, rechecks each SHA immediately before deletion, and verifies exactly 19 preserved refs + `main` afterward. Keep #142 open until the owner runs it and confirms the postconditions.


## Final live revalidation after collector HA integration — 2026-12-02 21:05 UTC

- All active PRs are resolved: PRs #282, #284, #285, and #286 are merged; the live open-PR count is zero.
- Current `main`: `c9dc9de03c95dba4104002b6b3bea4db03231859`.
- Live branch refs: 91. The complete live branch-name set exactly matches the committed manifest: 60 original cleanup candidates + 11 superseded temporary refs + 19 preserved legacy refs + protected `main`.
- Revalidated every present deletion target by exact ref SHA: 71/71 match `expectedSha`. All 19 preserve refs exist. Seven previously absent refs remain absent. Zero missing refs, zero unexpected refs, zero SHA mismatches.
- Release tags remain unchanged: `v1.0.0=5b4908b2ed336e00da29414ad7dabf60a3bec594`; `v1.0.0-rc.1=174d09ef4743829ae35726f61771b352d775363c`.
- The new collector branches from PRs #279/#282/#284/#285/#286 have all been merged and auto-deleted. Their changes are on main; none is part of the 71 cleanup targets.
- No branch refs have been deleted. This connected GitHub integration has no branch-ref deletion action.

**Owner-run final action:** the existing guarded script is now eligible for execution from the repository root with authenticated `gh` and `jq`:

~~~bash
bash scripts/ops/cleanup-stale-branches.sh
~~~

It rechecks zero open PRs, the complete 91-ref inventory, all 71 exact target SHAs, and both release tags before asking for the literal confirmation `DELETE`. It rechecks each target SHA immediately before deletion, then verifies exactly 19 preserved refs + `main` remain and that main and release tags are unchanged. GitHub does not provide atomic compare-and-delete; the script minimizes but cannot eliminate the race between its final read and ref deletion.

Expected post-cleanup inventory: exactly 20 refs. Do not close #142 until the owner runs the command and confirms the postconditions. This is repository maintenance only and does not authorize or establish external pilot readiness.


## Second-wave legacy branch reclassification — 2026-12-03

The owner-run cleanup from #142 removed its 71 exact-SHA targets and left the 19 legacy refs that the original manifest explicitly preserved, plus the later superseded #283 PR #288 branch. A fresh audit found that all 20 non-main refs can now be retired:

- Every W0/W1/W4 branch belongs to an issue that is closed as completed.
- Where a branch had an unmerged PR, a later replacement PR merged the implementation: #11 → #52; #12 → #71; #13 → #65; #14 → #75; #15 → #72; #30 → #113; #283 → #289/#290.
- Other completed issue branches are backed by merged PRs #38, #39, #42, and #105.
- The two #33 release branches are obsolete: the tag-only workflow branch was explicitly superseded in the #33 handoff, and the RC verification-only branch contains stale text. The immutable RC tag, successful exact-tag run #46449989234, and release evidence in #33 remain preserved; no tag is targeted.
- No active PR is associated with these 20 refs. The separate #291 implementation branch was merged in PR #292 as `b05abbdab56e9610ea01aea20c1e91b04b10c299` and auto-deleted.

### Exact ref inventory and disposition

| Branch | Captured tip | Evidence / disposition |
|---|---|---|
| `build/issue-11-monorepo-bootstrap` | `30d7df8301e3f3908ecc6eb9dae37d23b48fc458` | Merged PR #52 |
| `build/issue-11-monorepo-bootstrap-v2` | `3478576633bad383008ec1fa672d1a2dfa0c10d7` | Closed PR #45 superseded by #52 |
| `build/issue-11-monorepo-bootstrap-v3` | `26e090ae11eb1e8de93af8c1218ea7de95b13b29` | Closed PR #47 superseded by #52 |
| `build/issue-33-release-readiness-final` | `6a98f232d5a38f0aa9a3ae86461094d73ba9ceb7` | Closed unmerged PR #122; superseded tag-only workflow |
| `build/issue-33-release-v1.0.0-rc.1` | `83d5ce574033d0ace2764c854ef95fc9ac2e854d` | Verification-only branch; exact RC release evidence retained in #33 |
| `docs/issue-6-architecture-rfc` | `40859a003fc1a508675185e25375b3ffe4b298b3` | Merged PR #38 |
| `docs/issue-7-threat-model-privacy` | `8e869e67869c5a0e95653ecf93149239c3779d9a` | Merged PR #39 |
| `docs/issue-31-operator-troubleshooting` | `accb0d44059f4ba228a2a854dfc66fbceefb92d9` | Merged PR #105 |
| `docs/issue-283-postgres-deployment-evidence` | `3ec7e0df3ac36e9b8a2e6fc18c6fb3faa7047038` | Closed unmerged PR #288 superseded by #289/#290 |
| `feat/issue-8-decision-schema` | `e3ae8ba833aa5fac27bc3171875e01712ff36355` | Merged PR #42 |
| `feat/issue-12-python-sdk` | `88d264e17c7873cb3b6bdcc195dbb8dceacddf37` | Merged PR #71 |
| `feat/issue-12-python-sdk-clean` | `3016cf27315751f3250c7243c350c77378cd09d1` | Closed PR #70 superseded by #71 |
| `feat/issue-12-python-sdk-ready` | `6b5e0699c10a2850408fd52497d9e881a043fb65` | Closed PR #53 superseded by #71 |
| `feat/issue-12-python-sdk-rebased` | `5d3fc1172371cfa45ca5ac6f0c3f1e0955f14ffb` | Closed PR #64 superseded by #71 |
| `feat/issue-13-typescript-sdk` | `03654deb0098a81a0c1ca10af7a464b43da3d1a6` | Merged PR #65 |
| `feat/issue-14-deterministic-policy-evaluator` | `1a892c354536d6cf648b7eb7cec0eb72ebaaad3d` | Closed PR #62 superseded by #75 |
| `feat/issue-14-deterministic-policy-evaluator-rebased` | `2c5b807f72512eca9bf82fc2f0c8fafa7c957a1d` | Closed PR #67 superseded by #75 |
| `feat/issue-14-policy-evaluator-v2` | `000274e348181b7aa27ca60f3ae474b7037e5be1` | Closed PR #73 superseded by #75 |
| `feat/issue-15-provenance-builder-validator` | `db93e5c419311390c95366ae98cd7d5542684a0a` | Closed PR #66 superseded by #72 |
| `test/issue-30-synthetic-erp-adapter-flow` | `ba11a95e56797876182ade3855bed2e84300ab8b` | Closed PR #104 superseded by #113 |

The refreshed manifest now classifies 19 refs as exact-SHA cleanup candidates and one (#283/#288) as a superseded closed-PR ref. The preserve list is intentionally empty. The guarded script was updated to compute the preserve count dynamically and to verify the post-cleanup inventory as exactly `main`.

**No branch has been deleted by this PR.** After this PR merges and its temporary branch is automatically removed, run `bash scripts/ops/cleanup-stale-branches.sh` from an authenticated repository checkout. It will refuse to proceed if any PR is open, the live branch set differs, any exact SHA moved, or either release tag changed; it asks for the literal `DELETE` confirmation and verifies that only `main` remains. The GitHub integration used here exposes no branch-ref deletion action.
