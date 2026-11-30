# Branch naming policy

This document is the canonical source of truth for human-authored branch names in prefetchguard.

## Required pattern

```regex
^(main|(feat|fix|test|docs|refactor|perf|ci|build|chore|audit|quality)/issue-[0-9]+-[a-z0-9]+(-[a-z0-9]+)*)$
```

The only human-authored exception is the branch named exactly `main`. The repository default branch must remain `main`.

Allowed prefixes are exactly: `feat`, `fix`, `test`, `docs`, `refactor`, `perf`, `ci`, `build`, `chore`, `audit`, and `quality`.

Examples:
- `main`
- `feat/issue-123-add-request-prefetch`
- `fix/issue-124-handle-empty-cache`
- `docs/issue-125-update-contributor-guide`
- `chore/issue-126-refresh-ci-cache`

Invalid examples:
- `feature/issue-123-add-request-prefetch` (unsupported prefix)
- `feat/add-request-prefetch` (missing Issue reference)
- `feat/issue-add-request-prefetch` (missing numeric Issue number)
- `feat/issue-123` (missing slug)
- `agent/issue-123-add-request-prefetch` (identity/agent prefix is forbidden)
- `feat/issue-123_Add-request` (uppercase/underscore)
- `feat/issue-123-add--request` (repeated separator)

## Issue and slug requirements

Create or reuse a real, relevant GitHub Issue in this repository before creating a human task branch. Use its actual number in `issue-<number>`; never invent a number or substitute a command/session identifier. The slug must be lowercase ASCII kebab-case, describe the work, and contain no agent, command, session, date, or opaque identity.

## Local validation

Run:

```bash
python3 scripts/validate_branch_name.py --branch feat/issue-123-add-request-prefetch
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

The validator uses a full-string match and rejects bot refs. It is the executable source of truth; tests guard its behavior.

## Pull-request enforcement boundary

The `Branch Naming` workflow validates the actual PR head ref on `pull_request` events. This is post-creation validation: GitHub Actions PR CI does not prevent arbitrary branch/ref creation. Do not describe this check as a branch-creation hook or claim that all refs are blocked at creation time.

No bot exemption is currently configured because no bot-authored branch is part of the current inventory. If bot automation is introduced, any CI exemption must be narrowly scoped to the verified GitHub bot identity and must not change the human validator.

## Legacy transition

Policy applies immediately to new human-authored branches and PR heads. Historical refs are not rewritten or mass-deleted.

Inventory after merging the commit-message policy:
| Branch | Head SHA | Status | Disposition |
| --- | --- | --- | --- |
| `main` | Updated by merged PRs | Protected default | Compliant; preserve |
| `chore/commit-message-policy` | `c52a0da1bdb60db5f6e7fc3885265a47e86cd686` | PR #1 merged | Legacy name; no longer an active PR head |
| `chore/issue-2-enforce-issue-linked-branch-naming` | Updated by this PR | Open PR #3 | Compliant; preserve until merge |

PR #1 was merged after its commit-message validation workflow completed successfully. Its legacy branch name is retained only as historical metadata; it is not grandfathered as a compliant task-branch name. New work must use the required pattern. Do not rewrite historical refs.

## Ownership and changes

This document plus `scripts/validate_branch_name.py` define the policy. Any future policy change must update the validator, tests, this document, and the PR workflow together.
