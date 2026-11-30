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

Inventory at rollout:
| Branch | Head SHA | Status | Disposition |
| --- | --- | --- | --- |
| `main` | `92a3988b55c391c1d659004936a8b7857c326c59` | Protected default | Compliant; preserve |
| `chore/commit-message-policy` | `c52a0da1bdb60db5f6e7fc3885265a47e86cd686` | Open PR #1 head | Legacy/nonconforming; preserve unchanged pending an explicitly authorized lossless PR migration |

The open PR head is not silently grandfathered as compliant. Renaming it can close or disrupt its PR and review history, so it remains an outstanding compliance blocker until a lossless migration is explicitly authorized and verified. Do not rename or delete it as routine cleanup.

## Ownership and changes

This document plus `scripts/validate_branch_name.py` define the policy. Any future policy change must update the validator, tests, this document, and the PR workflow together.
