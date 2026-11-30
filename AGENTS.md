# Agent instructions

## Branch naming (mandatory)

Before creating a human-authored branch, find or create a real, relevant GitHub Issue in this repository. Use the exact issue-linked naming contract:

```regex
^(main|(feat|fix|test|docs|refactor|perf|ci|build|chore|audit|quality)/issue-[0-9]+-[a-z0-9]+(-[a-z0-9]+)*)$
```

Use the actual Issue number and a lowercase ASCII kebab-case work slug. Never put agent, command, session, date, or opaque identity in a branch name. Do not use unsupported prefixes or exceptions. Validate before pushing:

```bash
python3 scripts/validate_branch_name.py --branch <branch-name>
```

The validator rejects bot refs too. Do not rename or delete an existing open-PR branch as cosmetic cleanup; follow the legacy transition and PR-history safety requirements in [the canonical policy](docs/governance/branch-naming.md).

The GitHub Actions check validates PR head names after branch creation; it does not prevent arbitrary refs from being created.
