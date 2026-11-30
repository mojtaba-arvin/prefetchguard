# Parallel development and integration policy

## Purpose
Allow independent workstreams to progress concurrently while protecting shared contracts, main, and integration quality.

## Work unit rules
- One issue, one task branch, one focused PR. Use the real issue number in the branch name.
- Each issue states objective, non-goals, owned paths, dependencies, acceptance criteria, test strategy, and risks.
- Split by independently verifiable capability and ownership boundaries. Avoid issues that require several unrelated teams to edit the same files.
- If work falls outside the current issue, create a follow-up issue and keep the current PR scoped.

## Dependency states
Use these states in issue/PR planning:
- **Ready:** all required contracts and prerequisites are merged to main.
- **Contract-first:** implementation is blocked, but tests, fixtures, interfaces, or documentation can be prepared without inventing a conflicting contract.
- **Blocked:** a named prerequisite is not merged or a decision owner has not resolved a material conflict.
- **Integration:** implementation is merged or ready for integration against dependent components.

A task is not blocked by unrelated CI, review, or implementation work that does not change its inputs or owned paths.

## Wave execution
1. Start from the latest main and verify the actual base SHA.
2. Identify dependencies and shared contract owners before parallel execution.
3. Parallelize independent issues. Contract-first work must label provisional assumptions and avoid freezing an API.
4. Keep each PR narrow and avoid touching another task's owned paths.
5. When a shared schema/API change is needed, stop conflicting edits and create a focused contract change with one accountable owner.
6. Merge foundational contracts before dependent runtime implementations.
7. After a dependency merges, dependent branches must integrate the new contract using a normal merge/rebase only when safe; do not rewrite shared history.
8. Run integration tests when independently developed components meet.

## File ownership and collision control
- Every implementation issue lists exact owned directories/files and paths it must not change.
- Shared files such as schemas, root configuration, package manifests, CI workflows, and public exports require explicit coordination.
- If two issues need the same shared file, nominate one owner or split the shared change into a prerequisite issue.
- Do not use "last writer wins". Never overwrite another branch's work through the Contents API or an unreviewed concurrent edit.
- Keep generated files owned by the generator/configuration issue; do not hand-edit generated output.

## CI and merge discipline
- Local hooks provide early feedback only. CI and repository protection are authoritative.
- Developers may continue independent work while another PR's checks are queued or running.
- A PR must not merge while any required check is queued, running, skipped unexpectedly, cancelled, or failing.
- Check conclusions must correspond to the exact current PR head SHA. If the head changes, re-check.
- Respect required reviews, merge queues, and branch protection. Never bypass them.
- Prefer small PRs and merge dependency foundations first. Avoid unnecessary global CI dependencies that serialize unrelated packages.
- Use path-scoped jobs only when dependency coverage is proven; aggregate required gates must still detect relevant failures.
- Do not merge a dependent integration based only on mocks if its real contract has not been validated.

## Safe CI parallelism design
- Separate fast, deterministic unit/contract checks from slower integration, benchmark, and release checks.
- Run independent package jobs in parallel.
- Keep shared contract validation as an explicit prerequisite for affected jobs.
- Run expensive load tests manually or on a controlled schedule, while validating their report schema in normal PR CI.
- Avoid broad workflow concurrency cancellation that can cancel unrelated work. If concurrency groups are used, scope them to PR/ref and workflow purpose.
- A green aggregate job must depend on every required job and propagate failure, cancellation, and skipped states correctly.

## Branch lifecycle
- Create from latest main; never reuse one issue branch for another issue.
- Do not delete a branch until its PR is confirmed merged and no open work references it.
- Preserve historical refs and PR provenance. No force-push, destructive reset, or history rewrite.
- After merge, verify main contains the merge commit and required checks on the resulting main commit before closing dependent work.

## Completion evidence
Each PR description/report includes issue link, scope, changed paths, tests and exact commands, actual result, exact head SHA, CI check conclusions, known limitations, and follow-up issues. Distinguish local tests from GitHub Actions evidence.
