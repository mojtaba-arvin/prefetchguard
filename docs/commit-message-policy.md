# Commit message policy

This is the canonical commit-subject policy for prefetchguard. The same header contract applies to pull-request titles because this repository's squash-merge title setting uses the PR title as the resulting commit subject.

## Header

Use:

```text
<type>(<optional-scope>): <lowercase action-oriented summary>
<type>(<optional-scope>)!: <lowercase action-oriented summary>
```

- Allowed types: `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `ci`, `build`, `chore`, and `revert`.
- Type and optional scope are lowercase. A scope, when present, uses lowercase letters, digits, and hyphens; it must not be empty.
- Use one space after the colon.
- The summary starts with a lowercase letter, uses lowercase letters, digits, spaces, and hyphens, and must not end with a period.
- Maximum subject length: 100 characters.
- Prefer imperative, specific summaries (for example, `add`, `preserve`, `validate`). Imperative quality and whether the summary describes the intent are reviewed editorially; the validator does not pretend to infer grammar.
- Avoid vague subjects such as `updates`, `work`, `misc`, `fix stuff`, and `WIP`.

## Types

| Type | Use |
| --- | --- |
| `feat` | Add a user-visible or public capability |
| `fix` | Correct a defect |
| `docs` | Change documentation or specifications |
| `test` | Add or improve tests and verification |
| `refactor` | Restructure code without intended behavior change |
| `perf` | Improve performance with supporting evidence |
| `ci` | Change CI workflows or automation |
| `build` | Change packaging, dependencies, or build/release infrastructure |
| `chore` | Maintenance that does not fit a more specific type |
| `revert` | Revert a prior change |

## Breaking changes

Put `!` immediately before the colon and include a non-empty `BREAKING CHANGE:` footer in the full commit message. Explain the incompatible behavior and migration impact.

```text
feat(api)!: remove the legacy response field

BREAKING CHANGE: clients must read the replacement field
```

A PR title is validated as a header only; the full commit message must carry the footer when its subject has `!`.

## Validation and hooks

- Run `scripts/check-commit-message.sh <message-file>` to validate a full commit message.
- Run `scripts/check-commit-message.sh --subject "feat(core): add request tracing"` to validate a subject or PR title.
- Run `./scripts/install-commit-msg-hook.sh` once per clone to install the local `commit-msg` hook.
- Run `sh tests/test-commit-message-policy.sh` for local tests.
- CI validates the PR title and every commit returned by GitHub's paginated pull-request commits API. API failures, missing commit data, empty results, or invalid messages fail the validation job.
- The workflow's `PR Gate / required` job propagates the validation job's result. It becomes a merge control only after the exact check is required by branch protection or a ruleset.

The local hook is advisory: it can be bypassed or may not be installed. PR CI runs after a PR exists; it does not prevent arbitrary branch/ref creation. Do not describe the policy as required-at-merge enforcement until GitHub protection is confirmed to require `PR Gate / required`.

## Merge strategy and exceptions

The repository currently permits squash, merge-commit, and rebase merges. Squash titles are validated because the configured squash title is `COMMIT_OR_PR_TITLE`. All PR commit subjects are validated. There are no blanket bot, merge-commit, or revert-message bypasses; use the documented `revert` type for revert commits. GitHub-generated integration commits created after the PR checks are not PR commit inputs.

## Existing history

The initial commit predates this policy and is retained unchanged. Historical subjects are not rewritten. Apply the policy prospectively and remediate future branch commits before merge.
