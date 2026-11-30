# Contributing

## Branch names

Create or reuse a relevant GitHub Issue before creating a human-authored branch. Branch names must follow the canonical issue-linked contract documented in [Branch naming policy](docs/governance/branch-naming.md):

```text
<type>/issue-<number>-<lowercase-kebab-slug>
```

Allowed types: `feat`, `fix`, `test`, `docs`, `refactor`, `perf`, `ci`, `build`, `chore`, `audit`, `quality`. The only non-task human branch is exactly `main`.

Validate locally before pushing:

```bash
python3 scripts/validate_branch_name.py --branch feat/issue-123-add-request-prefetch
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

PR CI repeats validation against the actual head branch. This is a PR-time gate, not a control that prevents branch creation.
