# CI change-to-validation matrix

This matrix is the policy contract for path-selective GitHub Actions validation. The classifier is deliberately conservative: an unknown path, incomplete diff, malformed rename, or unavailable base/head selects full validation. A docs-only selection is valid only when every changed path is positively recognized as documentation.

## Stable always-on PR controls

- Branch Naming and PR Commit Message Policy workflows remain active for every PR.
- CI lint and secret scanning remain active for every PR.
- The changed-path classifier runs for every PR and default-branch push.
- The required aggregate check remains stable and must fail if classification fails, a selected job fails/cancels, or a required result is missing.
- The aggregate check distinguishes an intentional classifier-selected skip from an unexpected skip. It does not convert an unknown output into a skip.
- Workflow, classifier, policy, action-pin, and aggregate-gate changes select the full applicable validation matrix.

## Validation dimensions

| Classifier output | Existing validation job / workflow | Selection rule |
|---|---|---|
| docs | docs | docs/** and explicitly recognized root documentation files |
| python | python | Python SDKs, tests, scripts, Collector, and benchmark code |
| typescript | typescript | TypeScript core and TypeScript adapters; also canonical schemas/fixtures |
| langflow_adapter | langflow-adapter; langflow-docker-integration where host inputs change | Langflow/related LangChain adapter, shared core/policy, pinned deployment and acceptance inputs |
| llamaindex_adapter | llamaindex-adapter | LlamaIndex adapter and shared core/policy |
| haystack_adapter | haystack-adapter | Haystack adapter and shared core/policy; package-presence detection remains fail-closed |
| schema | schema | Canonical schemas, fixtures, and their validators |
| container_hardening | container-hardening | Collector service, Dockerfiles, Compose, deployment and security-container inputs |
| collector_published_image | collector-published-image | Published-image install verifier or explicit prebuilt Collector deployment inputs; not ordinary docs/source changes |
| dependency_audit | dependency-audit | Python/Node dependency manifests and lockfiles |
| python_distribution | Python Distribution Qualification workflow | P0 core/policy package, release verifier/tests, workflow/classifier, and publication-contract changes |

Lint, security, classifier, and stable required aggregation are not path-skipped. Branch naming and commit-message policy remain independent always-on PR workflows.

## Scenario selection

| Change class | Expected validation |
|---|---|
| Docs-only | docs plus always-on controls; no Python, TypeScript, adapter, container, published-image, dependency-audit, or distribution suites |
| Python core/policy | Python, P0 distribution, and shared-core adapter contract suites |
| Other Python SDK package | Python suite; dependency audit/distribution only when package metadata or release inputs change |
| Langflow/related LangChain adapter | Langflow adapter contract suite |
| LlamaIndex adapter | LlamaIndex adapter contract suite |
| Haystack adapter | Haystack package detection and adapter contract suite |
| TypeScript core/adapter | TypeScript compile/build |
| Collector service | Python suite and container hardening |
| Docker/Compose/deployment | Container hardening; add the specific adapter or published-image check only when its inputs change |
| Schema/fixture | Python, TypeScript, and schema validation |
| Python dependency/lockfile | Python, dependency audit, and P0 distribution qualification when P0 build inputs are affected |
| Node dependency/lockfile | TypeScript and dependency audit |
| Release verifier / P0 packaging | Python Distribution Qualification; published Collector image check only when its own consumer verifier or prebuilt image inputs change |
| P1/P2 Python package or adapter source, tests, manifest, or qualification script | Full eight-distribution wheel/sdist, package-test, clean-install, optional-extra, and `pip check` qualification; Langflow Docker/API acceptance remains selected for Langflow paths |
| Workflow, classifier, action pin, policy, or aggregate-gate change | Full applicable validation and classifier/gate contract tests |
| Mixed changes | Union of every applicable validation dimension |
| Rename/delete | Classify both old and new paths; if either is unknown, full validation |
| Unknown path, missing base SHA, failed diff, malformed output, or empty/unavailable diff | Full validation; never a low-cost skip |

## Artifact boundary

PR validation does not publish artifacts. GHCR/PyPI publication remains on its existing protected release/default-branch path. The Python Distribution Qualification workflow has a narrower trigger set: P0 core/policy, the two P0 publication-verifier scripts and their tests, the workflow contract tests, its own workflow, publish workflow, classifier/tests, and the two canonical P0/authorization ADRs. The adversarial release-guard tests still run for those ADR edits, but the Python 3.10–3.13 artifact matrix is skipped unless the classifier selects python_distribution. Generic dependency files and non-P0 Collector release scripts do not select the P0 matrix. Generic architecture-register, release-readiness, and operational-roadmap documentation do not start that workflow. A changed workflow is self-validated as CI code; it does not automatically publish a new image or package unless it changes the artifact's build inputs and the release process explicitly selects that producer.

## Evidence required for completion

For each representative scenario, retain the exact PR head SHA, event, changed paths, classifier output, selected/skipped job names and reasons, workflow run links/conclusions, queue time, critical-path duration, total runner-minutes, and started job count. Compare like-for-like events and runner/cache conditions. If a comparable baseline/optimized pair is unavailable, state that latency improvement is unmeasured.

## Observed baseline and high-risk evidence

Metrics below are calculated from the exact GitHub Actions run and job records linked in each row. Queue delay is the average and maximum `created_at → started_at` delay across executed jobs (skipped jobs excluded). Critical path is `earliest executed job start → latest executed job completion`. Runner-minutes are the sum of executed job durations, rounded to two decimals; this is aggregate runner time, not wall-clock duration.

| Scenario | Pull request / event | Actions run | Executed / skipped | Avg / max queue delay | Critical path | Runner-minutes | Result |
|---|---|---|---:|---:|---:|---:|---|
| Pre-optimization docs-only baseline | [#469](https://github.com/mojtaba-arvin/prefetchguard/pull/469) / PR | [CI #49457053107](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49457053107) | 15 / 1 | 13s / 29s | 74s | 4.00 | 15 executed jobs passed; one unrelated Langflow Docker job skipped. |
| Pre-optimization docs-only baseline | [#469](https://github.com/mojtaba-arvin/prefetchguard/pull/469) / PR | [Python Distribution #49457053187](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49457053187) | 9 / 0 | 7s / 23s | 49s | 4.10 | Adversarial guard and all eight Python/package matrix jobs passed. |
| High-risk CI-policy change | [#471](https://github.com/mojtaba-arvin/prefetchguard/pull/471) / PR | [CI #49460521603](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49460521603) | 17 / 0 | 39s / 77s | 219s | 5.43 | Full validation, including stable aggregate gate, passed. |
| High-risk CI-policy change | [#471](https://github.com/mojtaba-arvin/prefetchguard/pull/471) / PR | [Python Distribution #49460521504](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49460521504) | 10 / 0 | 30s / 163s | 69s | 4.47 | Classifier, adversarial release guard, and all eight Python/package matrix jobs passed. |
| Post-change docs-only routing | [#472](https://github.com/mojtaba-arvin/prefetchguard/pull/472) / PR | [CI #49461288982](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49461288982) | 7 / 10 | 3s / 4s | 26s | 0.77 | Exact head `09c98d85fb0bc79f9116fcdf8f917e8d41f29d40`; docs-only selected and Python Distribution workflow not triggered. |
| Source-only and mixed-routing integration | [#473](https://github.com/mojtaba-arvin/prefetchguard/pull/473) / PR | [CI #49480297673](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49480297673) | 8 / 9 | 33s / 80s | 165s | 1.17 | Exact head `089aa652c0abc281954c1e4e913b0d9009538246`; source-only and mixed Python+docs classifier fixtures ran; all selected jobs passed. |
| Post-merge main validation | main push | [CI #49480749983](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49480749983) | 8 / 9 | 52s / 98s | 162s | 0.90 | Main-head validation passed; unrelated adapter/product jobs were skipped. |

The pre-optimization docs-only baseline started 24 CI/distribution jobs (15 + 9). The post-change docs-only PR started 7 CI jobs and did not trigger Python Distribution: 17 fewer jobs, a 70.8% reduction in started CI/distribution jobs. Aggregate runner time for those two baseline workflows was 8.10 minutes; the optimized docs-only CI run used 0.77 runner-minutes. This is an observed single-sample comparison, not a controlled benchmark; runner/cache conditions differ, so it must not be interpreted as a guaranteed time or cost reduction. The separate branch-name and commit-message policy checks remain active for every PR and are outside the CI/distribution counts above.

High-risk CI-policy changes still select the full matrix: 17 CI jobs and 10 Python Distribution jobs all passed. Source-only and mixed routing are covered by temporary-Git-repository classifier fixtures on PR #473; the live mixed PR selected Python and docs together. Main push validation on the post-merge head also passed.

## Source-only and mixed-routing integration evidence

The classifier CLI integration tests exercise a source-only change (`tests/routing/probe.py`) and a mixed Python-plus-documentation change (`tests/routing/probe.py` with `docs/engineering/ci-change-matrix.md`) against temporary Git repositories. They assert the selected `python`/`docs` dimensions and verify that unrelated adapter, schema, container, dependency, published-image, distribution, and full-validation dimensions remain unselected. The CI workflow must also run these tests on the pull request head; the pull request itself includes both a Python test change and this documentation change so the live classifier selects both `python` and `docs`.
