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
| Workflow, classifier, action pin, policy, or aggregate-gate change | Full applicable validation and classifier/gate contract tests |
| Mixed changes | Union of every applicable validation dimension |
| Rename/delete | Classify both old and new paths; if either is unknown, full validation |
| Unknown path, missing base SHA, failed diff, malformed output, or empty/unavailable diff | Full validation; never a low-cost skip |

## Artifact boundary

PR validation does not publish artifacts. GHCR/PyPI publication remains on its existing protected release/default-branch path. The Python Distribution Qualification workflow has a narrower trigger set: P0 core/policy, the two P0 publication-verifier scripts and their tests, the workflow contract tests, its own workflow, publish workflow, classifier/tests, and the two canonical P0/authorization ADRs. The adversarial release-guard tests still run for those ADR edits, but the Python 3.10–3.13 artifact matrix is skipped unless the classifier selects python_distribution. Generic dependency files and non-P0 Collector release scripts do not select the P0 matrix. Generic architecture-register, release-readiness, and operational-roadmap documentation do not start that workflow. A changed workflow is self-validated as CI code; it does not automatically publish a new image or package unless it changes the artifact's build inputs and the release process explicitly selects that producer.

## Evidence required for completion

For each representative scenario, retain the exact PR head SHA, event, changed paths, classifier output, selected/skipped job names and reasons, workflow run links/conclusions, queue time, critical-path duration, total runner-minutes, and started job count. Compare like-for-like events and runner/cache conditions. If a comparable baseline/optimized pair is unavailable, state that latency improvement is unmeasured.

## Observed baseline and high-risk evidence

| Scenario | Pull request | Actions run | Job records | Started jobs | Result |
|---|---:|---|---:|---:|---|
| Pre-optimization docs-only baseline | [#469](https://github.com/mojtaba-arvin/prefetchguard/pull/469) | [CI #49457053107](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49457053107) | 16 | 15 | All completed successfully; one unrelated Langflow Docker job was skipped. |
| Pre-optimization docs-only baseline | [#469](https://github.com/mojtaba-arvin/prefetchguard/pull/469) | [Python Distribution #49457053187](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49457053187) | 9 | 9 | Adversarial guard and all eight Python/package matrix jobs completed successfully. |
| High-risk CI-policy change | [#471](https://github.com/mojtaba-arvin/prefetchguard/pull/471) | [CI #49460521603](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49460521603) | 17 | 17 | Full validation, including the stable aggregate gate, completed successfully. |
| High-risk CI-policy change | [#471](https://github.com/mojtaba-arvin/prefetchguard/pull/471) | [Python Distribution #49460521504](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49460521504) | 10 | 10 | Classifier, adversarial release guard, and all eight Python/package matrix jobs completed successfully. |
| Post-change docs-only routing | [#472](https://github.com/mojtaba-arvin/prefetchguard/pull/472) | [CI #49461288982](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49461288982) | 17 | 7 | Exact head `09c98d85fb0bc79f9116fcdf8f917e8d41f29d40`: docs-only selected; ten unrelated jobs skipped; no Python Distribution workflow was triggered. |

The pre-optimization docs-only baseline started 24 CI/distribution jobs (15 + 9). The post-change docs-only PR started 7 CI jobs and no distribution workflow: 17 fewer CI/distribution jobs, a 70.8% reduction; the two branch/commit policy checks remained on and are excluded from this comparison. The high-risk implementation PR intentionally selected the full validation matrix. Exact-head source-only and mixed-routing evidence is recorded below and in [issue #470](https://github.com/mojtaba-arvin/prefetchguard/issues/470).

Queue time, critical-path duration, and total runner-minutes are not reported here because the available run/job records did not expose comparable measurements. Job-start counts are the measured cost proxy; latency improvement remains unmeasured.


| Source-only and mixed-routing integration | [#473](https://github.com/mojtaba-arvin/prefetchguard/pull/473) | [CI #49480297673](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49480297673) | 17 | 8 | 9 | Exact head `089aa652c0abc281954c1e4e913b0d9009538246`: source-only and mixed Python+docs classifier fixtures ran in the integration test; the live mixed PR selected Python and docs, all 8 started jobs passed, and 9 unrelated jobs were skipped. |

The source-only fixture is a temporary Git repository containing only `tests/routing/probe.py`; the mixed fixture adds `docs/engineering/ci-change-matrix.md`. Both are exercised by the exact-head Python suite on PR #473. The live PR changes both a Python test and this documentation file, so the exact-head classifier selected `python` and `docs` together. The same run passed lint, security, classifier, Haystack path detection, docs, Python, Langflow path validation, and the stable `required` gate; unrelated adapter, TypeScript, schema, container-hardening, published-image, and dependency-audit jobs were skipped.

For comparable job-count evidence, the docs-only PR #472 started 7 of 17 CI jobs (10 skipped); the mixed/source-fixture PR #473 started 8 of 17 (9 skipped); and high-risk CI-policy PR #471 started all 17 CI jobs, with all 17 successful. PR #471's separate Python Distribution Qualification run started all 10 jobs and all passed. These are job-start counts, not runner-minute or wall-clock savings. The run/job records do not provide comparable runner-minute accounting; queue and critical-path durations are not used as a performance claim here, so latency improvement remains unmeasured.

## Source-only and mixed-routing integration evidence

The classifier CLI integration tests exercise a source-only change (`tests/routing/probe.py`) and a mixed Python-plus-documentation change (`tests/routing/probe.py` with `docs/engineering/ci-change-matrix.md`) against temporary Git repositories. They assert the selected `python`/`docs` dimensions and verify that unrelated adapter, schema, container, dependency, published-image, distribution, and full-validation dimensions remain unselected. The CI workflow must also run these tests on the pull request head; the pull request itself includes both a Python test change and this documentation change so the live classifier selects both `python` and `docs`.
