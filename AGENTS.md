# Agent instructions

These instructions are mandatory for every human or automated coding agent working in this repository. Read this file before taking action. For implementation work, also read the `prefetchguard-delivery` skill at `.agents/skills/prefetchguard-delivery/SKILL.md`.

## Operating principles
- Treat GitHub issues as the source of task scope, acceptance criteria, ownership, and dependencies.
- Read `docs/product/product-boundaries.md`, `docs/architecture/architecture-decisions.md`, `docs/engineering/parallel-development.md`, and `docs/engineering/evidence-integrity.md` before material product or architecture changes.
- If work is out of scope, create a separate issue. Do not silently expand the current task.
- Never claim an action, test, review, CI result, merge, release, or cleanup occurred unless the authoritative tool/result confirms it.
- Preserve user work and shared history. Never force-push, destructively reset, rewrite commits, bypass branch protection, or delete an active PR branch for cosmetic reasons.
- Ask for clarification before irreversible or scope-changing actions.

## Branch naming (mandatory)
Before creating a task branch, find or create a real, relevant GitHub Issue. Use the actual issue number and exact contract:

```regex
^(main|(feat|fix|test|docs|refactor|perf|ci|build|chore|audit|quality)/issue-[0-9]+-[a-z0-9]+(-[a-z0-9]+)*)$
```

Allowed task prefixes: `feat`, `fix`, `test`, `docs`, `refactor`, `perf`, `ci`, `build`, `chore`, `audit`, `quality`. Use lowercase ASCII kebab-case. Never put agent, command, session, date, or opaque identity in a branch name.

Validate before pushing:

```bash
python3 scripts/validate_branch_name.py --branch <branch-name>
```

The GitHub Actions workflow validates PR heads after branch creation; it does not prevent arbitrary refs from being created. See [branch naming policy](docs/governance/branch-naming.md).

## Scope and architecture
- PrefetchGuard governs externally generated prefetch candidates; it does not train or run predictors.
- Core SDKs remain framework-neutral; integrations remain optional.
- Privacy-safe metadata only. Raw prompts, document contents, embeddings, customer data, credentials, and tool arguments/results are prohibited by default.
- Policy evaluation must remain deterministic and constrained. No `eval`, `exec`, arbitrary expressions, implicit network calls, or hidden environment reads.
- Do not claim regulatory certification, legal compliance, security guarantees, compatibility, or performance without evidence.
- Material architecture/product decisions require an ADR or an update to the canonical decision register.

## Strict evidence integrity
- Never fabricate, infer, backfill, or selectively report tests, benchmark results, sample counts, approvals, security findings, compatibility, or CI status.
- Distinguish **measured**, **tested**, **estimated**, **simulated**, **fixture-derived**, **target**, and **unverified** information.
- Empirical results require raw machine-readable output, exact source SHA, configuration, dependency lock, environment/hardware, command, timestamps, sample counts, warm-up, repetitions, failures, exclusions, and analysis version.
- Report denominators, missing observations, uncertainty/variance, and percentiles where relevant. Preserve negative and inconclusive results.
- Derived summaries must be reproducible from retained raw outputs. If not, mark them unverified.
- Conclusions must not exceed the evidence. Document confounders and limitations.
- Never turn a fixture or synthetic scenario into a production-performance claim.

## Parallel work
Follow [parallel development policy](docs/engineering/parallel-development.md):
- One issue, one branch, one focused PR.
- Start from latest main; respect named dependencies and path ownership.
- Independent tasks may proceed while unrelated CI is running.
- Shared contracts/configuration require one coordinated owner.
- A queued/running check is not a pass. Verify required checks on the exact current PR head SHA.
- Merge only when GitHub protection permits it. Never bypass required checks or reviews.
- Delete a task branch only after its PR is confirmed merged and no other work depends on it.

## Tests and changes
- Add positive, negative, boundary, failure-path, and regression tests.
- Run targeted tests first, then the required local suite.
- Never weaken or remove coverage merely to obtain a green build.
- Keep optional integrations optional and test core imports without extras installed.
- Do not include real customer data, secrets, prompts, or document content in fixtures, logs, telemetry, screenshots, or examples.

## Local hooks
Install the local pre-commit and pre-push checks with:

```bash
sh scripts/install-agent-hooks.sh
```

Install the commit-message hook separately with:

```bash
sh scripts/install-commit-msg-hook.sh
```

Hooks are early feedback and can be bypassed or absent. CI and repository protection remain authoritative. Installers must refuse to overwrite unrelated existing hooks.

## Completion report
Report issue/PR links, branch, exact head SHA, changed paths, exact commands and actual outcomes, CI check names/conclusions tied to SHA, unresolved risks, follow-up issues, and merge/cleanup status. Use explicit labels such as `NOT RUN`, `RUNNING`, `FAILED`, `PASSED on <sha>`, and `NOT VERIFIED`.
