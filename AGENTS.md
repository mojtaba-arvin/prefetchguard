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

<!-- github-repository-bootstrap:skill-catalog:start -->
## Bootstrap Agent Skills

The public Bootstrap Agent Skills catalog is at `.agents/skills/README.md`. Load only Skills whose explicit triggers match the current task. This catalog is additive guidance: repository-local instructions, security requirements, privacy rules, and stronger governance always take precedence. Shared Bootstrap updates arrive through reviewed pull requests; never overwrite local customizations.
<!-- github-repository-bootstrap:skill-catalog:end -->

<!-- github-agent-gateway:required-operation-routing:start -->
## Required operation routing — do not stop at Connector capability gaps

### Canonical Gateway lifecycle Skill

For an existing Gateway installation, first read `.github/agent-gateway-skill.json`. Resolve the configured source repository through the exact `repository_config` and `repository_field` in that lock; resolve the pin through `source.ref_field`, then load `source.path` at the exact immutable `source.ref`. Confirm that `source.ref` equals `.github/agent-gateway.json`'s `gateway_ref`, and that the lock's `version` matches `VERSION` at that same source commit. Never load a floating branch/tag or silently substitute a local copy. A missing lock is expected during first-time INSTALL: use only the already-loaded, immutable, qualified Skill source and the operator-selected Gateway repository, then create the lock in the installation PR. Never infer or silently default the source repository. If an existing lock, configured repository, or pin is inconsistent, report the exact audit state and do not perform an upgrade until source qualification succeeds.

This section is an installed consumer instruction. Follow it even when the canonical Gateway Skill is not loaded in the current conversation.

**Choose the execution path from the requested operation's meaning, not from the list of direct GitHub Connector actions.** A missing direct action for a privileged operation is a reason to use the central Gateway, not a reason to abandon the task or improvise a raw API/CLI mutation.

### Routing decision

1. Classify the requested action before checking tool availability:
   - Routine collaboration and ordinary reads (read files, inspect Issues/PRs, create/comment on Issues/PRs, apply an existing Issue label) may use the connected GitHub integration when supported and authorized.
   - Privileged repository administration (delete a branch/ref, change repository metadata/template flag, manage rulesets or milestones, manage Environments, dispatch an allowlisted workflow, or another operation in the Gateway catalog) must be evaluated against the central Gateway catalog first.
   - Repository-local inspect/test/build execution uses task-v1 only.
2. For a privileged operation, read `.github/agent-gateway.json`. Its `gateway_repository` is the operator-selected Gateway Issue Inbox. Do not infer it from the target owner, the current repository, a prior unrelated conversation, or the upstream author's repository. If it is null/missing/invalid, stop before any Inbox write and ask the operator for the exact `OWNER/REPOSITORY`; do not silently fall back to upstream.
3. Inspect the configured Gateway's live `docs/product/capabilities.md` and `gateway/api_contract.py`. If the exact operation is registered, continue through Gateway even when the active direct Connector does not expose a matching delete/admin action. Do not invent a direct tool name or report that the operation is impossible solely because the Connector lacks it.
4. Before creating an Issue, use the authenticated GitHub integration to read actual metadata and `visibility` for both the configured Gateway and exact target. A public Gateway may receive only a positively verified public target. For private/internal/unknown targets, do not disclose the target identifier, ref, SHA, or payload in a public Inbox. Use an authorized private Gateway if configured; otherwise stop with the precise privacy blocker. Never rely on post-submission redaction.
5. Confirm the target is included in the Gateway App installation, the current GitHub actor is trusted by that Gateway, and the App has the exact minimum permissions for the operation. Missing grants or unknown state fail closed; never broaden permissions or bypass target protections.
6. Create exactly one Issue in the configured Gateway repository using `gateway-request:v1`, the exact registered operation and parameters, and a unique request ID. Do not put credentials or actor identity in the body.
7. Read the same Issue until its `gateway-result:v1` comment contains the same request ID and a terminal result. A preview, dispatch, or queued workflow is not success. Do not create a duplicate request while the original outcome is pending or ambiguous.
8. Independently perform target read-back by reading the target resource after a mutation when supported. For workflow dispatch, correlate the exact target run and verify its terminal conclusion. Report the exact result and any remaining race/verification limitation.

If the exact operation is not in the live Gateway registry, state the missing capability precisely. Do not substitute a direct connector/API/CLI mutation unless the user explicitly authorizes that fallback or Gateway is ineligible and the operation is not required to pass through Gateway.

### Task-v1 is not the privileged Gateway

The installed target-local task-v1 workflow is limited to `inspect`, `test`, and `build`, with `contents: read` and no secrets. It cannot delete refs or perform repository administration. Never try to extend it for privileged operations.

The Gateway Issue Inbox is not a native ChatGPT tool or MCP endpoint. ChatGPT uses the authenticated GitHub integration to create/read Issues in the configured Gateway repository. If that integration cannot access the configured Inbox, report that exact transport blocker; do not claim the Gateway was invoked.
<!-- github-agent-gateway:required-operation-routing:end -->
