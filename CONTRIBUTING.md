# Contributing

## Before starting
Read [Agent instructions](AGENTS.md), [Product boundaries](docs/product/product-boundaries.md), [Architecture decisions](docs/architecture/architecture-decisions.md), [Parallel development policy](docs/engineering/parallel-development.md), and the [security reporting policy](SECURITY.md). Every contribution must reference a real GitHub issue with objective, scope, non-goals, owned paths, dependencies, and acceptance criteria.

## Branch names
Create or reuse a relevant GitHub Issue before creating a task branch. Branch names must follow [Branch naming policy](docs/governance/branch-naming.md):

```text
<type>/issue-<number>-<lowercase-kebab-slug>
```

Allowed types: `feat`, `fix`, `test`, `docs`, `refactor`, `perf`, `ci`, `build`, `chore`, `audit`, `quality`. Use the actual issue number. Do not include agent/session identifiers.

Validate locally:

```bash
python3 scripts/validate_branch_name.py --branch feat/issue-123-add-request-prefetch
```

## Local hooks
Install local pre-commit and pre-push checks:

```bash
sh scripts/install-agent-hooks.sh
```

Install commit-message validation:

```bash
sh scripts/install-commit-msg-hook.sh
```

The installers refuse to overwrite unrelated existing hooks. Hooks are advisory local checks; CI and GitHub branch protection are authoritative.

## Commit messages and pull requests
Follow [Commit message policy](docs/commit-message-policy.md). PR CI validates the PR title and every commit message. Keep PRs focused on one issue, state owned paths, list tests and exact commands, report the exact head SHA, and disclose limitations and follow-up work.

## Repository validation

Install development dependencies and run the complete local validation set:

```bash
python -m pip install -r requirements-dev.txt build
make check
```

CI separates lint, Python tests/build, TypeScript compilation, schema validation, documentation links, and secret scanning. The aggregate `required` job fails closed if any component does not succeed. A workflow job is not a required branch-protection check unless repository settings explicitly configure it.

## Evidence integrity
Follow [Evidence integrity](docs/engineering/evidence-integrity.md). Never fabricate test or benchmark results. Label measured, tested, estimated, simulated, fixture-derived, target, and unverified claims distinctly. Retain raw outputs and environment metadata for empirical results. Include negative and inconclusive results and state limitations.

## Parallel work
Follow [Parallel development policy](docs/engineering/parallel-development.md). Independent tasks may proceed concurrently; shared schemas, public APIs, package manifests, root configuration, and CI workflows require explicit ownership. Never merge while required checks are pending or failing, and never bypass protection.

## Safety
Do not force-push, destructively reset, rewrite shared history, overwrite another contributor's changes, commit secrets, or use real customer data in fixtures. Never claim CI, review, merge, release, or cleanup succeeded without direct evidence.
