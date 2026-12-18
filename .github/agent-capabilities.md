# GitHub Agent Capabilities — Standard Contract

This document describes the canonical Gateway installation for this repository. The exact target files are defined by `templates/target-installation-manifest.json` and are copied from one reviewed immutable Gateway commit.

## Routine GitHub collaboration

Use the connected GitHub integration for ordinary Issue/PR collaboration and other routine operations it supports. These operations do not consume target Actions runners.

## Privileged repository administration

Check the live central Gateway capability catalog and exact operation registry before privileged repository-administration mutations. When the user explicitly requests Gateway, or the exact operation is registered and the target is eligible, use the central Gateway Issue Inbox. Do not silently substitute a direct connector/API/CLI mutation.

Public Gateway Inbox requests are allowed only for independently verified public targets. Never send private, internal, or unknown target identifiers or metadata to a public Gateway. Private targets require an authorized private Gateway instance or an explicitly authorized non-Gateway fallback.

The central Gateway API supports only registered, typed operations with operation-specific permissions and resource scope. It is not a generic shell, arbitrary REST/GraphQL proxy, or target-local privileged workflow.

## Repository-local task-v1 execution

The canonical target installation contains:

- `.github/agent-policy.json`
- `.github/workflows/agent-task.yml`
- `.github/agent-tasks/inspect.sh`
- `.github/agent-tasks/test.sh`
- `.github/agent-tasks/build.sh`

The policy uses a reviewed immutable Gateway commit SHA, explicit numeric trusted actor IDs, and exactly `inspect`, `test`, and `build`.

The target repository's own Actions workflow validates Issue/Issue-comment task envelopes and invokes only the fixed repository-owned script for the selected task type. Generic scripts autodetect supported repository conventions and fail closed when no supported convention is detected. Do not customize the canonical scripts per project.

## Security and permissions

- Target task jobs have `contents: read` only.
- Validation and execution receive no repository or Environment secrets.
- No PAT, GitHub App key, installation token, write token, central secret, private control repository, external runner, MCP server, hosted service, permanent worker, or cross-repository dispatch is used for task-v1.
- Authenticated identity comes from `github.actor_id`, not task text.
- The policy, workflow, and scripts stay on the protected default branch and are changed only through the target repository's normal PR governance.
- Task requests use the strict `agent-task:v1` JSON contract with a full immutable target commit SHA that is already merged into the protected default branch.

## Operational availability

Keep the canonical files and policy identical even when Actions are unavailable. Record the observed state:

- `AVAILABLE_VERIFIED`: harmless task completed and exact run/result were read back.
- `AVAILABLE_LIMITED`: standard integration exists but an evidenced organization/plan limitation prevents full operation.
- `NOT_ENABLED`: GitHub Actions are disabled in this repository or by organization policy.
- `NOT_GRANTED`: the requester cannot create the request Issue/comment or a required repository permission is denied.
- `UNVERIFIED`: canonical files exist but no successful end-to-end run/read-back exists.
- `NOT_IMPLEMENTED`: one or more canonical files are missing or differ from the standard.

Record the Gateway SHA, canonical file hashes, task request ID, exact workflow run ID, requested target SHA, conclusion, and result read-back. A file or template alone is not proof of availability.

## Task request format

Submit the following as the complete body of a non-PR Issue or Issue comment, replacing only the unique request ID and full target commit SHA:

```text
agent-task:v1
{
  "schema_version": 1,
  "request_id": "task-20261206-000001",
  "task_type": "inspect",
  "ref": "0123456789abcdef0123456789abcdef01234567"
}
```

Do not add prose, Markdown fences, shell commands, URLs, actor IDs, or extra fields.

## Current central capability examples

- GH-001 workflow dispatch: exact allowlisted workflow path, typed inputs, Actions:write on the exact target installation, and exact run read-back.
- GH-005 guarded branch deletion: exact ref and expected SHA; rejects default/protected branches, active ruleset matches, and open PR references; verifies ref absence.
- GH-006 repository label definitions: list/create/update/delete through the Gateway with Issues:read/write; distinct from applying/removing an existing Issue/PR label.
- GH-012 repository metadata: `rest.repository.metadata.get/update` for Description, complete Topics list, and boolean `is_template`; template flag is live E2E verified.
- GH-014 governance: repository rulesets only; Administration:write; no arbitrary repository settings or Organization/Enterprise governance.
- GH-017 milestones: repository-scoped list/create/update/delete; close via state update; deletion refuses open assigned Issues and verifies absence.
- GH-018 Projects v2: Organization-owned Projects only; requires Organization Projects read/write on the exact Organization plus relevant repository read permissions. Personal user-owned Projects are excluded and use a separate maintainer-only provisioner.

The Gateway mints a short-lived, least-privilege App installation token for the exact target. No App private key, JWT, installation token, PAT, local policy, or privileged Environment is copied into the target repository. Report each operation's exact target, permission scope, terminal result, and read-back.

### GH-019 — Repository Environment lifecycle

- Supported operations are typed `rest.environments.list`, `rest.environments.get`, `rest.environments.create`, `rest.environments.update`, and guarded `rest.environments.delete`.
- List/get require Actions: read and return metadata plus visible protection configuration only. Secret and variable values are never read or returned.
- Create/update require Actions: read and target-scoped Administration: write. Inputs are bounded reviewer, wait-timer, self-review, bypass, deployment-policy, and branch/tag-pattern fields; update additionally requires exact `updated_at`, visible-configuration SHA-256, and expected policy-name preconditions.
- Branch/tag types are submitted explicitly. GitHub's policy-list response may expose only IDs and names; when type is omitted on read-back, report it as unverified and do not claim full verification.
- Delete requires Actions: read, Administration: write, Deployments: read, and Contents: read on the exact target repository installation.
- Before deletion, inspect the Environment and supply its exact `updated_at` and `config_sha256`, plus both explicit confirmations: `confirm_delete_protection_rules: true` and `confirm_delete_environment_secrets: true`.
- Deletion removes the Environment, protection rules, deployment-branch restrictions, and all Environment secrets/variables. Never use it to remove an active approval gate; migrate and verify the replacement boundary first.
- The Gateway scans the target default branch's `.github/workflows/` and `templates/` paths and refuses deletion if the name is referenced or the scan is incomplete. It also refuses while any Deployment records remain.
- Verify post-delete absence with a GET returning 404. A successful DELETE response alone is not proof of success.

## Python/PyPI Trusted Publishing

- The repository-owned `publish-python.yml` workflow publishes through GitHub Actions OIDC. It does not require a dedicated Release App, a PyPI API token, or an independent `release-approval` Environment.
- Pending Publisher mapping: `prefetchguard-core` uses Environment `pypi`; `prefetchguard-policy` uses Environment `pypi-policy`. Both use workflow `publish-python.yml`.
- Each Environment must have custom deployment policies for `main` (branch) and `v*` (tag). Do not create a reviewer gate or `release-approval` Environment.
- A separate active tag ruleset for `v*` must prevent tag updates and deletion without blocking creation; do not add bypass actors or modify the existing default-branch ruleset.
- Current stable P0 release: `v1.1.2`, targeting exact source commit `1ddd48d053c2a75e62960a78d68e26b6a67f287c`. The historical `v1.1.1` tag/release and PyPI files remain immutable.
- Create version tags and GitHub Releases only through Gateway GH-007/GH-008 after exact-target GH-022 qualification. The current qualification is [Gateway issue #5244](https://github.com/mojtaba-arvin/github-agent-gateway/issues/5244), which verified `contents:write`, `actions:write`, and `administration:write` for this target.
- Use GH-001 to dispatch `publish-python.yml` only from protected `main` for an existing stable release tag when the release event was missed or a safe idempotent retry is explicitly intended. Never bypass the existing artifact filename/SHA-256 guard. A rebuilt artifact mismatch must fail closed; do not overwrite or re-upload a published version.
- `publish-python.yml` retries clean installs for bounded PyPI Simple-index propagation delays. For read-only post-publication installation verification without rebuilding or uploading, dispatch `verify-pypi-install.yml` from protected `main` through GH-001 with the exact `release_tag` input. It verifies tag/source SHA, canonical package metadata, clean installs of core, policy, and policy `[core]`, package versions, and `pip check`.
- v1.1.2 P0 publication and clean-index installation are verified by publish run [#49153888375](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49153888375) and standalone verifier [#49155418332](https://github.com/mojtaba-arvin/prefetchguard/actions/runs/49155418332). P1/P2 implementation, exact-head CI qualification, and protected publisher workflow are complete; public publication remains pending the eight Trusted Publisher mappings, PyPI SHA-256 read-back, and clean public-index installs.
- GH-001 optional P1/P2 publisher route: dispatch only `.github/workflows/publish-optional-python.yml` from protected `main`, with required string input `release_tag` and Gateway-injected string input `gateway_request_id`; the workflow run-name records both values. The workflow uses GitHub Environment `pypi` and builds only from the exact existing stable release tag. Keep `publish-python.yml` and `verify-pypi-install.yml` as the existing P0 routes; do not broaden GH-001 to arbitrary workflows.
- The eight remaining external Trusted Publisher mappings are `prefetchguard-provenance`, `prefetchguard-privacy`, `prefetchguard-langchain`, `prefetchguard-otel`, `prefetchguard-metrics`, `prefetchguard-audit`, `prefetchguard-alerts`, and `prefetchguard-langflow`. No P1/P2 publication is claimed or dispatched until every mapping is verified.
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


### GH-022 — Gateway instance qualification

- **Operation:** `gateway.instance.qualify` over Gateway Protocol v1.
- **Purpose:** qualify the operator-selected Gateway repository, immutable commit and Skill version, exact target repository, and the target's App installation before a Bootstrap parent consumes Gateway-owned files or performs a later operation.
- **Parameters:** the complete non-secret `instance_config` from `schemas/gateway-instance-config-v1.schema.json` plus an explicit `required_permissions` map. The numeric App ID is identity metadata, not a credential. Never include a token, private key, JWT, installation ID, or actor identity in the request.
- **Verification:** the protected Gateway workflow uses its read-only token for Gateway source reads and its exact-target App installation token for target metadata and `GET /installation/repositories`. The App ID and installation ID come from the protected token-mint action outputs. The operation never calls JWT-only `GET /installation` with an installation token.
- **Result:** require top-level `status: ok` and `data.qualification.status: GATEWAY_INSTANCE_QUALIFIED`; compare the returned Gateway ID/SHA/Skill version, App ID, target ID, installation ID, and explicit permission map. Every failure or mismatch stops the parent flow.
- **Safety:** GET-only; no target Issue, ref, commit, PR, workflow run, settings, or merge is created. A public Gateway qualifies public targets only; private/internal/unknown targets require an explicitly configured private Gateway and never fall back to a public Inbox.
- **Boundary:** qualification is not authorization for a later mutation. The parent still applies its own policy and obtains explicit user intent for high-impact actions.
<!-- github-agent-gateway:required-operation-routing:end -->
