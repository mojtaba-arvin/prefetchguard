---
name: prefetchguard-delivery
description: Safely plan, implement, validate, and integrate PrefetchGuard work using issue-linked branches, strict evidence integrity, product boundaries, and dependency-aware parallel delivery.
---

# PrefetchGuard delivery skill

## Mandatory startup
1. Read the repository-root `AGENTS.md`.
2. Read the relevant documents under `docs/architecture/`, `docs/product/`, and `docs/engineering/`.
3. Read the linked GitHub issue and its acceptance criteria. Search related issues, open PRs, and current main before changing scope.
4. Confirm the working tree and branch state. Never overwrite, reset, force-push, or repurpose another task's work.
5. If no real relevant issue exists, create one before creating a task branch. Use the actual issue number in the branch name.

## Issue and plan quality
- Split work by independently testable capability and clear file ownership, not arbitrary line counts.
- Record objective, non-goals, scope, ownership, dependencies, acceptance criteria, test strategy, risks, and rollout/migration impact.
- Keep shared contracts in explicit contract issues. Do not let parallel tasks silently redefine schemas or public interfaces.
- Distinguish prerequisites from optional integration opportunities. Do not serialize independent work behind unrelated CI.
- Create follow-up issues for out-of-scope defects or newly discovered work; do not smuggle unrelated features into a PR.

## Branch and change safety
- Branch pattern is defined by `docs/governance/branch-naming.md`. Use the real issue number and an allowed prefix.
- Start each task branch from the latest `main`; one issue per branch and one focused PR per issue.
- Never bypass branch protection, required checks, reviews, or merge queues.
- Never force-push, reset shared history, rewrite existing commits, or delete an active PR branch for cosmetic reasons.
- Do not claim a branch, PR, check, review, merge, release, or cleanup succeeded until the relevant GitHub result confirms it.
- A running or queued check is not a pass. Verify the exact PR head SHA and all required checks immediately before merge.
- Keep unrelated work moving while other PR checks run, provided dependencies and file ownership permit it.

## Product boundaries
- PrefetchGuard governs externally generated prefetch candidates; it does not train or run a predictor.
- Keep core SDKs framework-neutral. Integrations are optional packages and must not become mandatory core dependencies.
- OSS v1 boundaries and exclusions are defined in `docs/product/product-boundaries.md`.
- Never add hidden vendor-specific integrations, enterprise-only guarantees, or unapproved data collection.
- Do not describe regulatory mappings as certification or legal compliance.

## Strict evidence and scientific integrity
- Never fabricate, infer, backfill, or selectively report tests, benchmark results, sample counts, approvals, security findings, compatibility, or CI status.
- Label every datum as measured, estimated, simulated, fixture-derived, or a target. Never blend these categories.
- For empirical runs, preserve raw machine-readable output, exact source SHA, configuration, dependency lock, environment/hardware, command, timestamp, sample counts, warm-up, repetitions, failures, exclusions, and analysis version.
- Report denominators, missing observations, uncertainty/variance, and P50/P95/P99 where relevant. Do not silently drop outliers or failed runs.
- Define protocol, baselines, metrics, and exclusions before running comparative experiments. Preserve negative and inconclusive results.
- Derived summaries must be reproducible from retained raw outputs. If a result cannot be reproduced, mark it unverified and explain why.
- Phrase conclusions no more strongly than the evidence supports; document confounders and limitations.
- Security tests must not be represented as a security certification or proof of absence of vulnerabilities.

## Implementation and tests
- Prefer the smallest cohesive change that satisfies the issue.
- Add positive, negative, boundary, failure-path, and regression tests.
- Test deterministic behavior, cancellation, timeout, malformed input, privacy leakage, and telemetry/storage failures where relevant.
- Never weaken or skip an existing test to make a PR green without an explicit issue, documented rationale, and replacement coverage.
- Run the narrowest relevant tests first, then the full required local suite. Report exact commands and exit status.
- Keep optional integrations optional and test core imports without their extras installed.
- Avoid real customer data, secrets, prompts, and document contents in fixtures, logs, telemetry, screenshots, and examples.

## Parallel work and merge protocol
1. Consult `docs/engineering/parallel-development.md` and the dependency graph in the roadmap issue.
2. Work concurrently only when prerequisites are merged or the issue explicitly allows contract-first preparation.
3. Respect path ownership. If a shared file must change, stop and coordinate a single owner or create a separate contract issue.
4. Rebase/update only with a safe fast-forward or normal merge strategy; never rewrite a shared branch.
5. A PR may be reviewed while unrelated CI runs, but it may merge only when its own required checks pass for its exact head SHA and branch protection allows it.
6. Merge in dependency order. After a contract merge, notify dependent workstreams and rerun their integration tests.
7. Clean up a task branch only after its PR is confirmed merged and no other work depends on it.

## Required completion report
State:
- issue and PR links;
- branch and exact head SHA;
- changed paths and user-visible behavior;
- exact tests/commands and actual outcomes;
- CI check names, conclusions, and SHA;
- unresolved risks, limitations, and follow-up issues;
- merge state and branch cleanup state.

Use explicit labels such as `NOT RUN`, `RUNNING`, `FAILED`, `PASSED on <sha>`, and `NOT VERIFIED`. Never use "done" to imply an unverified gate passed.
